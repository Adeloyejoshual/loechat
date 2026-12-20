"""Build an isolated, source-attributed CCPE + SQuAD candidate SFT corpus.

No text is synthesized. SQuAD passages/answers are retained verbatim; CCPE
assistant turns preserve conversation history. Reject rows that exceed 576 tokens
rather than truncating source content. The 40-prompt LoeLM reviewer set is never read.
"""
from __future__ import annotations
import argparse,hashlib,json,re
from pathlib import Path
from urllib.parse import quote
from bpe_tokenizer import LoeLMBPETokenizer

ROOT=Path(__file__).resolve().parent
DEFAULT_RAW=ROOT/'data/external_acquisition_v1/raw'
DEFAULT_OUT=ROOT/'data/external_acquisition_v1/structured'
DEFAULT_BPE=ROOT/'data/external_acquisition_v1/tokenizer/ccpe-tokenizer.json'
CONTEXT=576
EMAIL=re.compile(r'\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b',re.I)
PHONE=re.compile(r'(?<!\d)(?:\+?\d{1,3}[ .-]?)?(?:\(?\d{3}\)?[ .-]?)\d{3}[ .-]\d{4}(?!\d)')

def sha(p:Path)->str:return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(s:str)->str:return ' '.join(s.casefold().split())
def file_meta(path:Path,root:Path,rev:str,source_id:str,license_id:str,license_url:str,attribution:str):
    repo={'ccpe-m':'google-research-datasets/ccpe','squad-v1.1':'rajpurkar/SQuAD-explorer','nq-open':'google-research-datasets/natural-questions'}[source_id]
    repo_path={'ccpe-m':path.name,'squad-v1.1':f'dataset/{path.name}','nq-open':f'nq_open/{path.name}'}[source_id]
    return {'source_document_id':source_id,'source_revision':rev,'source_file':str(path.relative_to(root)),
      'source_file_sha256':sha(path),'source_url':f'https://github.com/{repo}/blob/{rev}/{repo_path}',
      'source_license':license_id,'license_url':license_url,'permitted_use':'commercial_with_share_alike' if 'SA-' in license_id else ('commercial_with_attribution' if license_id.startswith('CC-BY') else 'unreviewed'),
      'attribution_required':'yes','source_attribution':attribution}
def row_fits(row,tok):
    prompt=row['prompt'].strip()
    formatted=prompt if prompt.startswith('User:') and prompt.endswith('Assistant:') else f'User: {prompt}\nAssistant:'
    prefix=tok.encode(formatted);answer=tok.encode(row['response'].strip())
    # The encoder input length is prefix + answer + EOS; BOS is shifted out.
    return bool(answer) and len(prefix)+len(answer)+1<=CONTEXT

def build(raw:Path,out:Path,bpe_path:Path):
    ccpe=raw/'ccpe'/'data.json'; squad_train=raw/'squad'/'train-v1.1.json'; squad_dev=raw/'squad'/'dev-v1.1.json'; nq_train=raw/'nq_open'/'NQ-open.train.jsonl'; nq_dev=raw/'nq_open'/'NQ-open.dev.jsonl'
    for p in (ccpe,squad_train,squad_dev,nq_train,nq_dev):
        if not p.is_file():raise FileNotFoundError(p)
    fit_manifest_path=bpe_path.parent/'tokenizer_fit_manifest.json'
    if not fit_manifest_path.is_file():raise FileNotFoundError(f'Tokenizer fit provenance is required: {fit_manifest_path}')
    fit_manifest=json.loads(fit_manifest_path.read_text(encoding='utf-8'))
    if fit_manifest.get('source_family')!='ccpe-m' or fit_manifest.get('tokenizer_sha256')!=sha(bpe_path):
        raise ValueError('Tokenizer artifact does not match the declared CCPE-only fit manifest.')
    fit_corpus=fit_manifest_path.parent/'ccpe_fit.txt'
    if not fit_corpus.is_file() or sha(fit_corpus)!=fit_manifest.get('fit_corpus_sha256'):
        raise ValueError('Tokenizer-fit source text is missing or its hash does not match the fit manifest.')
    tok=LoeLMBPETokenizer.from_file(bpe_path)
    ccpe_rev='2c9cd30f33f3a154b5a27d015333679262ff36f5'; squad_rev='eee5fdbf62f8613a7812b03419e6b29617b74fd1'; nq_rev='fb26a3073b1fe636c97302890a27b491d6530130'
    cc_meta=file_meta(ccpe,raw,ccpe_rev,'ccpe-m','CC-BY-4.0','https://creativecommons.org/licenses/by/4.0/','Filip Radlinski, Krisztian Balog, Bill Byrne, Karthik Krishnamoorthi; CCPE paid crowd-worker contributors')
    sq_license='CC-BY-SA-4.0'
    sq_url='https://creativecommons.org/licenses/by-sa/4.0/'
    sq_attr='SQuAD: Pranav Rajpurkar, Jian Zhang, Konstantin Lopyrev, Percy Liang; Wikipedia contributors; crowd-worker questions; CC BY-SA 4.0'
    sq_train_meta=file_meta(squad_train,raw,squad_rev,'squad-v1.1',sq_license,sq_url,sq_attr)
    sq_dev_meta=file_meta(squad_dev,raw,squad_rev,'squad-v1.1',sq_license,sq_url,sq_attr)
    nq_license='CC-BY-SA-3.0';nq_url='https://creativecommons.org/licenses/by-sa/3.0/';nq_attr='Natural Questions/NQ-Open: Kwiatkowski et al. (2019), Lee et al. (2019), Google Research; anonymized aggregated user queries and Wikipedia answers; CC BY-SA 3.0'
    nq_train_meta=file_meta(nq_train,raw,nq_rev,'nq-open',nq_license,nq_url,nq_attr)
    nq_dev_meta=file_meta(nq_dev,raw,nq_rev,'nq-open',nq_license,nq_url,nq_attr)
    cc_data=json.loads(ccpe.read_text(encoding='utf-8')); cc_train=[];cc_dev=[];cc_stats={'input_conversations':len(cc_data),'input_turns':0,'assistant_turns':0,'pii_flagged_conversations':0,'same_role_conversations_excluded':0,'over_context_turns':0,'empty_turns':0}
    seen_ids=set()
    for conv in cc_data:
        cid=str(conv.get('conversationId',''))
        if not cid or cid in seen_ids:continue
        seen_ids.add(cid); utterances=conv.get('utterances',[]);cc_stats['input_turns']+=len(utterances)
        if any(EMAIL.search(str(u.get('text',''))) or PHONE.search(str(u.get('text',''))) for u in utterances):
            cc_stats['pii_flagged_conversations']+=1;continue
        if any(u.get('speaker')==v.get('speaker') for u,v in zip(utterances,utterances[1:])):
            cc_stats['same_role_conversations_excluded']+=1;continue
        history=[]
        for u in utterances:
            text=str(u.get('text','')).strip();speaker=u.get('speaker')
            if not text:cc_stats['empty_turns']+=1;continue
            if speaker=='ASSISTANT' and any(x[0]=='User' for x in history):
                cc_stats['assistant_turns']+=1
                row={**cc_meta,'source_record_id':f'ccpe-m:conversation:{cid}:utterance:{u.get("index")}','task':'conversation','domain':'movie_preference_elicitation',
                  'conversation_id':cid,'source_message_id':str(u.get('index')),
                  'prompt':'\n'.join(f'{r}: {t}' for r,t in history)+'\nAssistant:', 'response':text}
                # Context is not silently clipped: omit this turn if full history+target exceeds 576.
                if not row_fits(row,tok):cc_stats['over_context_turns']+=1
                else:cc_train.append(row)
            history.append(('User' if speaker=='USER' else 'Assistant',text))
    sq_stats={'train_articles':0,'dev_articles':0,'train_questions':0,'dev_questions':0,'train_eligible':0,'dev_eligible':0,'over_context':0,'invalid_answer_spans':0,'unanswerable':0}
    def parse_squad(path,meta,split):
        blob=json.loads(path.read_text(encoding='utf-8'));rows=[];titles=set()
        for article in blob.get('data',[]):
            title=article.get('title','').strip();titles.add(title)
            wiki='https://en.wikipedia.org/wiki/'+quote(title.replace(' ','_'),safe='()_,.-')
            for para_i,para in enumerate(article.get('paragraphs',[])):
                context=para.get('context','').strip()
                context_hash=hashlib.sha256(context.encode('utf-8')).hexdigest()
                for qa in para.get('qas',[]):
                    sq_stats[f'{split}_questions']+=1
                    answers=qa.get('answers') or []
                    if not answers:
                        sq_stats['unanswerable']+=1;continue
                    answer=str(answers[0].get('text','')).strip()
                    if not answer or answer not in context:
                        sq_stats['invalid_answer_spans']+=1;continue
                    prompt=f'Use the passage to answer the question.\nPassage: {context}\nQuestion: {qa["question"].strip()}'
                    row={**meta,'source_record_id':f'squad-v1.1:{split}:article:{hashlib.sha256(title.encode()).hexdigest()[:16]}:qa:{qa.get("id")}','task':'question_answer','domain':'Wikipedia_reading_comprehension',
                      'source_article_title':title,'source_article_url':wiki,'source_paragraph_index':para_i,'source_context_sha256':context_hash,
                      'source_record_id_upstream':qa.get('id'),'prompt':prompt,'response':answer}
                    if not row_fits(row,tok):sq_stats['over_context']+=1;continue
                    rows.append(row)
        sq_stats[f'{split}_articles']=len(titles);sq_stats[f'{split}_eligible']=len(rows)
        return rows,titles
    sqtr,titles_tr=parse_squad(squad_train,sq_train_meta,'train');sqva,titles_va=parse_squad(squad_dev,sq_dev_meta,'dev')
    if titles_tr&titles_va:raise ValueError(f'SQuAD articles overlap train/dev: {len(titles_tr&titles_va)}')
    nq_stats={'train_questions':0,'dev_questions':0,'train_eligible':0,'dev_eligible':0,'pii_flagged':0,'over_context':0,'empty_or_missing_answer':0}
    def parse_nq(path,meta,split):
        rows=[]
        for lineno,line in enumerate(path.read_text(encoding='utf-8').splitlines(),1):
            obj=json.loads(line);nq_stats[f'{split}_questions']+=1
            q=str(obj.get('question','')).strip();ans=[str(x).strip() for x in obj.get('answer',[]) if str(x).strip()]
            if not q or not ans:nq_stats['empty_or_missing_answer']+=1;continue
            if EMAIL.search(q) or PHONE.search(q) or EMAIL.search(ans[0]) or PHONE.search(ans[0]):nq_stats['pii_flagged']+=1;continue
            rowhash=hashlib.sha256((q+'|'+ans[0]).encode()).hexdigest()[:16]
            rid=f'nq-open:{split}:line:{lineno}:sha:{rowhash}'
            row={**meta,'source_record_id':rid,'task':'question_answer','domain':'open_domain_natural_question',
              'source_row_number':lineno,'prompt':q,'response':ans[0],'quality_review_status':'candidate_unreviewed'}
            if not row_fits(row,tok):nq_stats['over_context']+=1;continue
            rows.append(row)
        nq_stats[f'{split}_eligible']=len(rows);return rows
    nqtr=parse_nq(nq_train,nq_train_meta,'train');nqva=parse_nq(nq_dev,nq_dev_meta,'dev')
    # Deduplicate exact normalized prompt/answer pairs across source files. Keep the
    # first original record deterministically; do not synthesize or multiply examples.
    train=cc_train+sqtr+nqtr;dev=cc_dev+sqva+nqva
    seen=set();dedup_train=[];dedup_dev=[];dropped={'train':0,'development':0}
    for rows,dest,label in ((train,dedup_train,'train'),(dev,dedup_dev,'development')):
        for r in rows:
            key=(norm(r['prompt']),norm(r['response']))
            if key in seen:dropped[label]+=1;continue
            seen.add(key);dest.append(r)
    train,dev=dedup_train,dedup_dev
    train_prompt_keys={norm(r['prompt']) for r in train};seen_dev=set();dedup_dev_prompts=[];dropped['development_prompt_overlap']=0
    for r in dev:
        key=norm(r['prompt'])
        if key in train_prompt_keys:
            dropped['development_prompt_overlap']+=1;continue
        if key in seen_dev:
            dropped['development_prompt_overlap']+=1;continue
        seen_dev.add(key);dedup_dev_prompts.append(r)
    dev=dedup_dev_prompts
    for r in train+dev:r['quality_review_status']='candidate_unreviewed'
    for name,rows in [('train',train),('development',dev)]:
        ids=[r['source_record_id'] for r in rows]
        if len(ids)!=len(set(ids)):raise ValueError(f'Duplicate source_record_id in {name}')
        out.mkdir(parents=True,exist_ok=True)
        (out/f'{name}.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    train_convs={r['conversation_id'] for r in cc_train};dev_convs={r['conversation_id'] for r in cc_dev}
    if train_convs&dev_convs:raise ValueError('CCPE conversation leakage across split')
    manifest={'dataset':'LoeLM external SFT acquisition v1','context_tokens':CONTEXT,'tokenizer_path':str(bpe_path),'tokenizer_sha256':sha(bpe_path),'tokenizer_vocab':tok.vocab_size,'tokenizer_fit_source_families':['ccpe-m'],'tokenizer_fit_corpus_path':'loelm/data/external_acquisition_v1/tokenizer/ccpe_fit.txt','tokenizer_fit_corpus_sha256':sha(fit_corpus),'tokenizer_fit_manifest_sha256':sha(fit_manifest_path),'tokenizer_fit_eligible_conversations':fit_manifest['eligible_conversations'],
      'source_files':[cc_meta,sq_train_meta,sq_dev_meta,nq_train_meta,nq_dev_meta],'split_policy':'CCPE train-only, after excluding conversations with adjacent repeated roles and PII regex hits; SQuAD official train/dev partitions with disjoint article titles; NQ-Open official train/dev partitions. Tokenizer fitted only on CCPE training text; all development source families (SQuAD, NQ-Open) are excluded from pretraining and tokenizer fitting.',
      'ccpe':cc_stats,'squad':sq_stats,'nq_open':nq_stats,'duplicates_removed':dropped,'counts':{'training_examples':len(train),'development_examples':len(dev),'ccpe_train_conversations':len(train_convs),'ccpe_development_conversations':len(dev_convs),'ccpe_train_assistant_turn_examples':sum(r['source_document_id']=='ccpe-m' for r in train),'ccpe_development_assistant_turn_examples':sum(r['source_document_id']=='ccpe-m' for r in dev),'squad_train_examples':sum(r['source_document_id']=='squad-v1.1' for r in train),'squad_development_examples':sum(r['source_document_id']=='squad-v1.1' for r in dev),'nq_train_examples':sum(r['source_document_id']=='nq-open' for r in train),'nq_development_examples':sum(r['source_document_id']=='nq-open' for r in dev)},
      'training_source_families':sorted({r['source_document_id'] for r in train}),'development_source_families':sorted({r['source_document_id'] for r in dev}),
      'license_evidence':[{'source_family':'ccpe-m','evidence_url':f'https://github.com/google-research-datasets/ccpe/blob/{ccpe_rev}/README.md','evidence_sha256':'334e587e68cae97d935bf8a196634571f57f563d72583771bced1d26ac2cb98f','evidence':'Repository copyright notice expressly identifies CC BY 4.0; describes dialogues from two paid crowdworkers.'},{'source_family':'squad-v1.1','evidence_url':'https://rajpurkar.github.io/SQuAD-explorer/','evidence':'Official dataset website states downloads are distributed under CC BY-SA 4.0; contexts are Wikipedia article excerpts; questions are crowdworker-written.'},{'source_family':'nq-open','evidence_url':f'https://github.com/google-research-datasets/natural-questions/blob/{nq_rev}/nq_open/README.md','evidence_sha256':'8b675521da3fa142ac6bda38c9bcfcc8cff0e2d6128be53a062ed55fb53f7b87','evidence':'Official NQ-Open README states all Natural Questions data are CC BY-SA 3.0; source paper describes anonymized aggregated Google search queries and Wikipedia answers.'}],
      'admission_status':'candidate_only_owner_rights_and_human_quality_review_required','reviewer_prompts_read':False,'training_started':False,'rights_note':'Dataset-level license evidence is recorded and permits reuse under stated attribution/share-alike terms, subject to independent owner review of contributor rights, derivative obligations and record-level privacy. No legal opinion is claimed.'}
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(manifest,ensure_ascii=False,indent=2))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--raw',type=Path,default=DEFAULT_RAW);ap.add_argument('--output',type=Path,default=DEFAULT_OUT);ap.add_argument('--bpe',type=Path,default=DEFAULT_BPE);a=ap.parse_args();build(a.raw,a.output,a.bpe)

"""Reproducible read-only gate for the redesigned assistant-training data."""
from __future__ import annotations
import argparse,collections,csv,hashlib,json,re
from pathlib import Path
from validate_english_manifest import validate_english_manifest
from bpe_tokenizer import LoeLMBPETokenizer
from finetune import encode_instruction
from conversation_format import format_assistant_prompt


def norm(text:str)->str:return ' '.join(text.casefold().split())

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--manifest',type=Path,default=Path('loelm/data_sources_en_candidate.csv'));ap.add_argument('--documents',type=Path,default=Path('loelm/data/candidate_documents'));ap.add_argument('--dataset',type=Path,default=Path('loelm/data/pipeline_redesign_v1'));ap.add_argument('--tokenizer',type=Path,default=Path('loelm/experimental_runs/pipeline-redesign-v1/tokenizer-2048.json'));ap.add_argument('--test-prompts',type=Path,default=Path('loelm/reviewer_batches/candidate-evaluation-v1/prompts.jsonl'));ap.add_argument('--context',type=int,default=576);ap.add_argument('--exposure-manifest',type=Path,default=Path('loelm/data/modern/manifest.json'));ap.add_argument('--pretraining-text',type=Path,default=Path('loelm/data/modern/pretrain_train.txt'));ap.add_argument('--tokenizer-fit-text',type=Path,default=Path('loelm/data/candidate_training.txt'));a=ap.parse_args()
    validate_english_manifest(a.manifest)
    manifest=list(csv.DictReader(a.manifest.open(encoding='utf-8-sig')));byid={r['document_id']:r for r in manifest}
    source_rows=[json.loads(x) for x in (a.dataset/'approved_source_documents.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()]
    train=[json.loads(x) for x in (a.dataset/'train.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()]
    val=[json.loads(x) for x in (a.dataset/'validation.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()]
    test=[json.loads(x) for x in a.test_prompts.read_text(encoding='utf-8').splitlines() if x.strip()]
    tokenizer=LoeLMBPETokenizer.from_file(a.tokenizer)
    failures=[];hash_bad=[];provenance_bad=[];role_bad=[];eos_bad=[];overs=[];excluded=[]
    for source in source_rows:
        rec=byid.get(source['source_document_id'])
        if not rec or rec.get('rights_review_status')!='approved' or rec.get('split')!='train' or rec.get('permitted_use') not in {'commercial','public-domain','permission-granted'}:
            hash_bad.append(source['source_document_id']);continue
        if hashlib.sha256(source['content'].encode('utf-8')).hexdigest()!=source.get('content_sha256') or source.get('content_sha256')!=rec.get('content_sha256'):
            hash_bad.append(source['source_document_id'])
    for row in train+val:
        src=byid.get(row.get('source_document_id'))
        keys=('source_document_id','source_revision','source_url','source_license','permitted_use','attribution_required','rights_review_status','source_record_id')
        mapped={'source_revision':'source_revision','source_url':'source_url','source_license':'license','permitted_use':'permitted_use','attribution_required':'attribution_required','rights_review_status':'rights_review_status'}
        if any(not row.get(k) for k in keys) or not src or any(row.get(out)!=src.get(inp) for out,inp in mapped.items()):
            provenance_bad.append(row.get('source_record_id'))
        if not row.get('prompt','').strip() or not row.get('response','').strip():failures.append(row.get('source_record_id'))
        if any(term in (row.get('source_document_id','')+' '+row.get('source_url','')).casefold() for term in ('openstax','lin-says','lin says','sensus')):
            excluded.append(row.get('source_record_id'))
        try:
            formatted=format_assistant_prompt(row['prompt'])
            role_ids=tokenizer.encode(formatted)
            if not formatted.startswith('User: ') or not formatted.endswith('Assistant:') or role_ids[0]!=tokenizer.user_token_id or role_ids[-1]!=tokenizer.assistant_token_id:
                role_bad.append(row.get('source_record_id'))
            x,y,mask=encode_instruction(row['prompt'],row['response'],tokenizer,a.context)
            if y[-1]!=tokenizer.eos_token_id or mask[-1]!=1.0:eos_bad.append(row['source_record_id'])
            if not x or len(x)>a.context:overs.append(row['source_record_id'])
        except (ValueError,KeyError,TypeError) as e:overs.append((row.get('source_record_id'),str(e)))
    group=lambda r:r['source_record_id'].rsplit(':assistant:',1)[0] if ':assistant:' in r['source_record_id'] else r['source_record_id']
    train_groups={group(r) for r in train};val_groups={group(r) for r in val}
    train_prompts={norm(r['prompt']) for r in train};val_prompts={norm(r['prompt']) for r in val};test_prompts={norm(r['prompt']) for r in test}
    exposure=json.loads(a.exposure_manifest.read_text(encoding='utf-8')) if a.exposure_manifest.exists() else {}
    # Source-family exposure is distinguished from row/group overlap. The manifest
    # records which repository sources were included in the pretraining mixture.
    pretrain_families={s['slug'] for s in exposure.get('sources',[]) if s.get('splits',{}).get('train',0)}
    family_alias={'google-taskmaster':'google-taskmaster','the-turing-way':'the-turing-way','basic-english-seed-v1':'basic-english-seed-v1'}
    def family(r):
        sid=r.get('source_document_id','')
        if sid.startswith('google-taskmaster'):return 'google-taskmaster'
        if sid.startswith('the-turing-way'):return 'the-turing-way'
        if sid=='basic-english-seed-v1':return sid
        return sid.split('-',1)[0]
    candidate_manifest=list(csv.DictReader(a.manifest.open(encoding='utf-8-sig')))
    candidate_families=set()
    for rec in candidate_manifest:
        sid=rec.get('document_id','')
        if sid.startswith('google-taskmaster'):candidate_families.add('google-taskmaster')
        elif sid.startswith('the-turing-way'):candidate_families.add('the-turing-way')
        elif sid=='basic-english-seed-v1':candidate_families.add(sid)
    pretrain_families |= candidate_families
    dev_families={family(r) for r in val}
    known_pretrain_text=a.pretraining_text.read_text(encoding='utf-8',errors='ignore') if a.pretraining_text.exists() else ''
    known_tokenizer_text=a.tokenizer_fit_text.read_text(encoding='utf-8',errors='ignore') if a.tokenizer_fit_text.exists() else ''
    normalized_pretrain=norm(known_pretrain_text);normalized_tokenizer=norm(known_tokenizer_text)
    dev_text_hits=[]
    for r in val:
        rid=r.get('source_record_id')
        hits=[]
        for field in ('prompt','response'):
            snippet=norm(r.get(field,''))
            if len(snippet)>=40 and snippet in normalized_pretrain:hits.append('pretraining_text:'+field)
            if len(snippet)>=40 and snippet in normalized_tokenizer:hits.append('tokenizer_fit_text:'+field)
        if hits:dev_text_hits.append({'source_record_id':rid,'hits':hits})
    dev_source_rows=[r.get('source_document_id') for r in val if family(r) in pretrain_families]
    dup_train=len(train)-len({(norm(r['prompt']),norm(r['response'])) for r in train})
    dup_val=len(val)-len({(norm(r['prompt']),norm(r['response'])) for r in val})
    report={'manifest_sha256':hashlib.sha256(a.manifest.read_bytes()).hexdigest(),'tokenizer':{'sha256':hashlib.sha256(a.tokenizer.read_bytes()).hexdigest(),'vocab_size':tokenizer.vocab_size,'role_ids':{'User:':tokenizer.user_token_id,'Assistant:':tokenizer.assistant_token_id},'special_ids':{'PAD':tokenizer.pad_token_id,'BOS':tokenizer.bos_token_id,'EOS':tokenizer.eos_token_id}},
      'counts':{'source_documents':len(source_rows),'train':len(train),'validation':len(val),'independent_test_prompts':len(test),'train_tasks':dict(collections.Counter(r['task'] for r in train)),'validation_tasks':dict(collections.Counter(r['task'] for r in val)),'train_sources':dict(collections.Counter(r['source_document_id'] for r in train)),'validation_sources':dict(collections.Counter(r['source_document_id'] for r in val))},
      'checks':{'source_hash_or_eligibility_failures':hash_bad,'row_provenance_failures':provenance_bad,'empty_examples':failures,'excluded_source_rows':excluded,'role_boundary_failures':role_bad,'eos_not_supervised':eos_bad,'context_or_encoding_failures':overs,'duplicate_train_pairs':dup_train,'duplicate_validation_pairs':dup_val,'source_group_overlap':sorted(train_groups&val_groups),'development_source_families':sorted(dev_families),'development_source_families_seen_in_pretraining':sorted(dev_families&pretrain_families),'development_rows_from_pretraining_source_families':dev_source_rows,'development_exact_text_hits_in_pretraining_or_tokenizer_fit':dev_text_hits,'train_validation_prompt_overlap':len(train_prompts&val_prompts),'train_test_prompt_overlap':len(train_prompts&test_prompts),'validation_test_prompt_overlap':len(val_prompts&test_prompts),'all_encoded_rows_fit_context':not overs and a.context>=128},
      'sequence_lengths':{'max':max([len(encode_instruction(r['prompt'],r['response'],tokenizer,a.context)[0]) for r in train+val],default=0),'context':a.context},
      'rights_caveat':'This validates existing manifest permissions/declarations and exact source hashes, not an independent legal opinion.'}
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()

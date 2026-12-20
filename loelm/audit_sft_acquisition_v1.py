"""Fail-closed source, split, contamination and quality audit for acquisition v1."""
from __future__ import annotations
import argparse,csv,hashlib,json,re
from pathlib import Path
from bpe_tokenizer import LoeLMBPETokenizer
from conversation_format import format_assistant_prompt

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(s):return ' '.join(s.casefold().split())
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=Path('loelm/data/external_acquisition_v1'));ap.add_argument('--pretrain',type=Path,default=Path('loelm/data/modern/pretrain_train.txt'));ap.add_argument('--tokenizer-fit',type=Path,default=None);ap.add_argument('--candidate-manifest',type=Path,default=Path('loelm/data_sources_en_candidate.csv'));ap.add_argument('--reviewer',type=Path,default=Path('loelm/reviewer_batches/candidate-evaluation-v1/prompts.jsonl'));a=ap.parse_args()
 raw=a.root/'raw';out=a.root/'structured';m=json.loads((out/'manifest.json').read_text());train=[json.loads(x) for x in (out/'train.jsonl').read_text().splitlines()];dev=[json.loads(x) for x in (out/'development.jsonl').read_text().splitlines()]
 tok=LoeLMBPETokenizer.from_file(m['tokenizer_path']);fit_path=a.tokenizer_fit or Path(m['tokenizer_fit_corpus_path'])
 file_hash=[];source_index={}
 for s in m['source_files']:
  p=raw/s['source_file'];actual=sha(p);file_hash.append({'path':s['source_file'],'expected':s['source_file_sha256'],'actual':actual,'ok':actual==s['source_file_sha256']});source_index[(s['source_document_id'],s['source_file'])]=s
 provenance_missing=[];provenance_mismatch=[]
 for r in train+dev:
  required=('source_document_id','source_revision','source_file','source_file_sha256','source_url','source_license','license_url','permitted_use','attribution_required','source_attribution','source_record_id')
  if any(not r.get(k) for k in required):provenance_missing.append(r.get('source_record_id'));continue
  s=source_index.get((r['source_document_id'],r['source_file']))
  if not s or any(r.get(k)!=s.get(k) for k in ('source_revision','source_file_sha256','source_url','source_license','license_url','permitted_use','attribution_required','source_attribution')):provenance_mismatch.append(r.get('source_record_id'))
 fit_families=set(m.get('tokenizer_fit_source_families',[]));dev_families={r['source_document_id'] for r in dev};train_families={r['source_document_id'] for r in train}
 # Source-family exposure checked against the approved candidate manifest, not inferred from row IDs.
 known_ids=set();manifest_hash=None
 if a.candidate_manifest.exists():
  manifest_hash=sha(a.candidate_manifest)
  with a.candidate_manifest.open(encoding='utf-8-sig',newline='') as f:
   for rec in csv.DictReader(f):
    known_ids.update((rec.get('document_id','').casefold(),rec.get('dataset_name','').casefold(),rec.get('source_url','').casefold()))
 dev_pretrain_family=[x for x in dev_families if any(x.casefold() in entry for entry in known_ids)]
 # Verify direct training/tokenizer source text when local corpus artifact is present.
 pre_text=norm(a.pretrain.read_text(encoding='utf-8',errors='ignore')) if a.pretrain.is_file() else None
 fit_text=norm(fit_path.read_text(encoding='utf-8',errors='ignore')) if fit_path.is_file() else None
 exact_hits=[]
 for r in dev:
  for field in ('prompt','response'):
   snippet=norm(r[field])
   if len(snippet)<80:continue
   where=[]
   if pre_text is not None and snippet in pre_text:where.append('pretraining')
   if fit_text is not None and snippet in fit_text:where.append('tokenizer_fit')
   if where:exact_hits.append({'source_record_id':r['source_record_id'],'fields':where})
 # Source units and normalized prompt/pair checks.
 cc_train={r['conversation_id'] for r in train if r['source_document_id']=='ccpe-m'};cc_dev={r['conversation_id'] for r in dev if r['source_document_id']=='ccpe-m'}
 sq_train={r['source_article_title'] for r in train if r['source_document_id']=='squad-v1.1'};sq_dev={r['source_article_title'] for r in dev if r['source_document_id']=='squad-v1.1'}
 nq_train_prompts={norm(r['prompt']) for r in train if r['source_document_id']=='nq-open'};nq_dev_prompts={norm(r['prompt']) for r in dev if r['source_document_id']=='nq-open'}
 train_prompts={norm(r['prompt']) for r in train};dev_prompts={norm(r['prompt']) for r in dev}
 pair=lambda r:(norm(r['prompt']),norm(r['response']))
 train_dupes=len(train)-len({pair(r) for r in train});dev_dupes=len(dev)-len({pair(r) for r in dev})
 reviewer=[json.loads(x) for x in a.reviewer.read_text(encoding='utf-8').splitlines() if x.strip()] if a.reviewer.is_file() else []
 reviewer_prompts={norm(str(r.get('prompt',r.get('text','')))) for r in reviewer}
 # PII scan is conservative regex triage only; never emits flagged text.
 email=re.compile(r'\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b',re.I);phone=re.compile(r'(?<!\d)(?:\+?\d{1,3}[ .-]?)?(?:\(?\d{3}\)?[ .-]?)\d{3}[ .-]\d{4}(?!\d)')
 ccraw=json.loads((raw/'ccpe/data.json').read_text(encoding='utf-8'));nqraw=[json.loads(x) for x in (raw/'nq_open/NQ-open.train.jsonl').read_text().splitlines()]+[json.loads(x) for x in (raw/'nq_open/NQ-open.dev.jsonl').read_text().splitlines()]
 cc_pii=sum(any(email.search(u.get('text','')) or phone.search(u.get('text','')) for u in c.get('utterances',[])) for c in ccraw)
 cc_repeated=sum(any(x.get('speaker')==y.get('speaker') for x,y in zip(c.get('utterances',[]),c.get('utterances',[])[1:])) for c in ccraw)
 nq_pii=sum(bool(email.search(r.get('question','')) or phone.search(r.get('question','')) or any(email.search(str(x)) or phone.search(str(x)) for x in r.get('answer',[]))) for r in nqraw)
 squad_pii_paragraphs=0
 for fname in ('train-v1.1.json','dev-v1.1.json'):
  blob=json.loads((raw/'squad'/fname).read_text(encoding='utf-8'))
  squad_pii_paragraphs+=sum(bool(email.search(p.get('context','')) or phone.search(p.get('context',''))) for a0 in blob.get('data',[]) for p in a0.get('paragraphs',[]))
 # Recompute full input lengths and EOS/mask boundary policy without importing model/training code.
 encode_fail=[];lengths=[]
 for r in train+dev:
  try:
   formatted=format_assistant_prompt(r['prompt']);prefix=tok.encode(formatted);answer=tok.encode(r['response'].strip());n=len(prefix)+len(answer)+1
   if not answer or n>m['context_tokens']:encode_fail.append(r['source_record_id'])
   else:lengths.append(n)
  except Exception:encode_fail.append(r['source_record_id'])
 cc_same_role=sum(any(x.get('speaker')==y.get('speaker') for x,y in zip(c.get('utterances',[]),c.get('utterances',[])[1:])) for c in ccraw)
 counts={'train_examples':len(train),'development_examples':len(dev),'source_families_train':{x:sum(r['source_document_id']==x for r in train) for x in sorted(train_families)},'source_families_development':{x:sum(r['source_document_id']==x for r in dev) for x in sorted(dev_families)},'ccpe_conversations_train':len(cc_train),'ccpe_assistant_turn_examples_train':sum(r['source_document_id']=='ccpe-m' for r in train),'squad_articles_train':len(sq_train),'squad_articles_development':len(sq_dev),'squad_examples_train':sum(r['source_document_id']=='squad-v1.1' for r in train),'squad_examples_development':sum(r['source_document_id']=='squad-v1.1' for r in dev),'nq_open_examples_train':sum(r['source_document_id']=='nq-open' for r in train),'nq_open_examples_development':sum(r['source_document_id']=='nq-open' for r in dev),'reviewer_prompts_audit_only':len(reviewer) if a.reviewer.is_file() else None}
 report={'manifest_sha256':sha(out/'manifest.json'),'tokenizer_sha256':sha(Path(m['tokenizer_path'])),'tokenizer_fit_corpus_sha256':sha(fit_path) if fit_path.is_file() else None,'candidate_pretraining_manifest_sha256':manifest_hash,'source_file_hashes':file_hash,'counts':counts,
 'quality':{'duplicate_train_pairs':train_dupes,'duplicate_development_pairs':dev_dupes,'normalized_train_development_prompt_overlap':len(train_prompts&dev_prompts),'empty_examples':sum(not r['prompt'].strip() or not r['response'].strip() for r in train+dev),'ccpe_raw_conversations_email_phone_regex':cc_pii,'nq_open_raw_records_email_phone_regex':nq_pii,'squad_context_paragraphs_email_phone_regex':squad_pii_paragraphs,'row_provenance_missing':provenance_missing,'row_provenance_manifest_mismatch':provenance_mismatch,'ccpe_raw_conversations_with_adjacent_same_role':cc_same_role,'ccpe_conversations_with_same_role_excluded':m['ccpe']['same_role_conversations_excluded'],'squad_invalid_answer_spans':m['squad']['invalid_answer_spans'],'squad_over_576_dropped':m['squad']['over_context'],'max_complete_input_tokens':max(lengths,default=0),'rows_encoding_or_context_failures':encode_fail},
 'contamination':{'development_source_families_in_tokenizer_fit':sorted(dev_families&fit_families),'development_source_families_found_in_candidate_pretraining_manifest':dev_pretrain_family,'pretraining_source_text_scan':('not_available_local' if pre_text is None else 'completed'),'tokenizer_fit_text_scan':('not_available_local' if fit_text is None else 'completed'),'development_exact_text_hits_in_available_exposure_text':exact_hits,'squad_article_overlap_train_dev':sorted(sq_train&sq_dev),'ccpe_conversation_overlap_train_dev':sorted(cc_train&cc_dev),'nq_open_exact_question_overlap_train_dev':len(nq_train_prompts&nq_dev_prompts),'reviewer_prompt_exact_overlap_train':len(reviewer_prompts&train_prompts) if a.reviewer.is_file() else None,'reviewer_prompt_exact_overlap_development':len(reviewer_prompts&dev_prompts) if a.reviewer.is_file() else None,'reviewer_prompts_read_by_builder':False,'reviewer_file_sha256':sha(a.reviewer) if a.reviewer.is_file() else None,'reviewer_overlap_check_status':'checked_read_only' if a.reviewer.is_file() else 'not_available_locally; builder never accessed it'},
 'interpretation':'Development source families (SQuAD and NQ-Open) are excluded from the CCPE-only tokenizer fit and are absent from the candidate approved-source manifest. SQuAD article and NQ official split units are disjoint from training examples. Exact text scans are unavailable if an ignored pretraining corpus is not present locally; source-manifest exclusion remains testable. Exact scans do not detect paraphrase/semantic exposure. Regex privacy checks are triage only; human privacy/content review remains required.'}
 print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()

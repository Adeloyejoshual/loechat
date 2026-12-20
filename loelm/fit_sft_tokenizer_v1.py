"""Fit an isolated 2,048-token tokenizer on CCPE training dialogue only."""
from __future__ import annotations
import argparse,hashlib,json,re
from pathlib import Path
from bpe_tokenizer import train_bpe_tokenizer
ROOT=Path(__file__).resolve().parent
EMAIL=re.compile(r'\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b',re.I)
PHONE=re.compile(r'(?<!\d)(?:\+?\d{1,3}[ .-]?)?(?:\(?\d{3}\)?[ .-]?)\d{3}[ .-]\d{4}(?!\d)')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def fit(raw:Path,output:Path,vocab_size:int=2048):
 source=raw/'ccpe/data.json';data=json.loads(source.read_text(encoding='utf-8'));blocks=[];excluded_same_role=excluded_pii=0;turns=0
 for conv in data:
  utterances=conv.get('utterances',[])
  if any(a.get('speaker')==b.get('speaker') for a,b in zip(utterances,utterances[1:])):excluded_same_role+=1;continue
  if any(EMAIL.search(str(u.get('text',''))) or PHONE.search(str(u.get('text',''))) for u in utterances):excluded_pii+=1;continue
  turns+=len(utterances)
  blocks.append('\n'.join(('User' if u.get('speaker')=='USER' else 'Assistant')+': '+str(u.get('text','')).strip() for u in utterances if str(u.get('text','')).strip()))
 output.mkdir(parents=True,exist_ok=True);corpus=output/'ccpe_fit.txt';tokenizer=output/'ccpe-tokenizer.json'
 corpus.write_text('\n\n'.join(blocks)+'\n',encoding='utf-8')
 fit_result=train_bpe_tokenizer(corpus,tokenizer,vocab_size=vocab_size,min_frequency=2)
 record={'source_family':'ccpe-m','source_revision':'2c9cd30f33f3a154b5a27d015333679262ff36f5','source_file':'ccpe/data.json','source_file_sha256':sha(source),'eligible_conversations':len(blocks),'eligible_source_turns':turns,'excluded_adjacent_same_role_conversations':excluded_same_role,'excluded_email_phone_pattern_conversations':excluded_pii,'fit_corpus_path':str(corpus),'fit_corpus_sha256':sha(corpus),'tokenizer_path':str(tokenizer),'tokenizer_sha256':sha(tokenizer),'vocab_size':fit_result['vocab_size'],'context_setting_unchanged':576,'development_source_families_not_used':['squad-v1.1','nq-open'],'reviewer_prompts_read':False}
 (output/'tokenizer_fit_manifest.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(record,ensure_ascii=False,indent=2));return record
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--raw',type=Path,default=ROOT/'data/external_acquisition_v1/raw');ap.add_argument('--output',type=Path,default=ROOT/'data/external_acquisition_v1/tokenizer');ap.add_argument('--vocab-size',type=int,default=2048);a=ap.parse_args();fit(a.raw,a.output,a.vocab_size)

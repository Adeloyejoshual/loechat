"""Compare byte and locally trained BPE token/sequence efficiency without model training."""
from __future__ import annotations
import argparse,json,re,statistics
from pathlib import Path
from tokenizer import LoeLMTokenizer
from bpe_tokenizer import LoeLMBPETokenizer
from finetune import encode_instruction


def describe(text: str, byte, bpe) -> dict:
    b_ids=byte.encode(text); p_ids=bpe.encode(text)
    words=re.findall(r"\S+",text)
    one_token=sum(len(bpe.encode(w))==1 for w in words)
    return {'utf8_bytes':len(text.encode('utf-8')),'byte_tokens':len(b_ids),'bpe_tokens':len(p_ids),
      'bpe_tokens_per_byte':len(p_ids)/max(1,len(text.encode('utf-8'))),
      'byte_roundtrip':byte.decode(b_ids)==text,'bpe_roundtrip':bpe.decode(p_ids)==text,
      'words':len(words),'single_bpe_token_word_fraction':one_token/max(1,len(words)),
      'byte_vocab_coverage':'100% of bytes by construction',
      'bpe_oov_count':0 if bpe.decode(p_ids)==text else None}


def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--bpe',type=Path,required=True); ap.add_argument('--train-text',type=Path,required=True); ap.add_argument('--heldout-text',type=Path,required=True); ap.add_argument('--sft-train',type=Path); ap.add_argument('--sft-validation',type=Path); ap.add_argument('--output',type=Path); a=ap.parse_args()
    byte=LoeLMTokenizer(); bpe=LoeLMBPETokenizer.from_file(a.bpe)
    report={'tokenizer':'byte vs byte-level BPE','bpe_vocab_size':bpe.vocab_size,'role_token_ids':{'User:':bpe.user_token_id,'Assistant:':bpe.assistant_token_id},
      'training_corpus':describe(a.train_text.read_text(encoding='utf-8'),byte,bpe),
      'heldout_corpus_read_only':describe(a.heldout_text.read_text(encoding='utf-8'),byte,bpe)}
    for name,path in [('sft_train',a.sft_train),('sft_validation',a.sft_validation)]:
      if path:
        rows=[json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
        lengths=[len(encode_instruction(r['prompt'],r['response'],bpe,100000)[0]) for r in rows]
        report[name]={'rows':len(rows),'mean_sequence_tokens':statistics.mean(lengths),'max_sequence_tokens':max(lengths),
          'p95_sequence_tokens':sorted(lengths)[int(.95*(len(lengths)-1))],
          'rows_fitting_context':{str(n):sum(x<=n for x in lengths) for n in (128,256,512,576)}}
    out=json.dumps(report,ensure_ascii=False,indent=2)+'\n'
    if a.output:a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(out,encoding='utf-8')
    print(out)
if __name__=='__main__':main()

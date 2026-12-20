"""Reproducible read-only diagnostics for LoeLM checkpoints and byte generation.

Example:
  .venv/bin/python loelm/diagnose_generation.py --output loelm/reviewer_batches/candidate-evaluation-v1/diagnostics.json
No checkpoint is written or modified.
"""
from __future__ import annotations
import argparse, hashlib, json, math, re
from collections import Counter
from pathlib import Path
import torch
from model import LoeLM
from tokenizer import LoeLMTokenizer, tokenizer_from_checkpoint

CHECKPOINTS = [Path('loelm/checkpoints/loelm-en-v2.pt'), Path('loelm/experimental_runs/loelm-en-english-candidate-2026-12-19.pt')]
PROMPT = 'User: What is the capital city of Kenya? Answer with the city name.\nAssistant:'


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024), b''): h.update(chunk)
    return h.hexdigest()


def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--output',type=Path); args=ap.parse_args()
    report={'invariant_tests':{},'checkpoints':{}}
    tok=LoeLMTokenizer()
    samples=['', 'the', 'LoeLM: café — 你好 🌍', 'User: Hi\nAssistant: Hello!']
    roundtrips={s:tok.decode(tok.encode(s))==s for s in samples}
    report['invariant_tests']['byte_tokenizer_roundtrip']=roundtrips
    report['invariant_tests']['token_mapping']={'a_id':tok.encode('a')[0], 'a_decode':tok.decode([97]), 'the_ids':tok.encode('the'), 'special_ids':{'pad':tok.pad_token_id,'bos':tok.bos_token_id,'eos':tok.eos_token_id,'vocab_size':tok.vocab_size}, 'bos_eos_sequence':tok.encode_training_text('x'), 'specials_omitted_by_default':tok.decode([tok.bos_token_id,120,tok.eos_token_id])=='x'}
    # Target construction is x[t] -> x[t+1], and EOS is a supervised final target.
    seq=tok.encode_training_text('ab')
    report['invariant_tests']['shifted_target']={'sequence':seq,'input':seq[:-1],'target':seq[1:],'aligned':seq[:-1]==[tok.bos_token_id,97,98] and seq[1:]==[97,98,tok.eos_token_id]}
    for path in CHECKPOINTS:
        model=LoeLM.from_checkpoint(str(path),map_location='cpu').eval()
        tokenizer=tokenizer_from_checkpoint(path)
        c=torch.load(path,map_location='cpu',weights_only=True)
        ids=tokenizer.encode(PROMPT,add_bos=True)[-model.config.max_sequence_length:]
        x=torch.tensor([ids],dtype=torch.long)
        with torch.inference_mode():
            logits=model(x)['logits']
            changed=x.clone(); changed[0,-1]=ord('!') if changed[0,-1].item()!=ord('!') else ord('?')
            logits_changed=model(changed)['logits']
            causal=bool(torch.allclose(logits[:,:-1],logits_changed[:,:-1],atol=1e-6,rtol=1e-5))
            # Verify padding is ignored in the loss by appending a PAD target with a
            # matching input position (same real tokens; target-only corruption at PAD).
            xx=torch.tensor([[97,98]],dtype=torch.long); yy=torch.tensor([[98,99]],dtype=torch.long)
            base=float(model(xx,yy)['loss'])
            xp=torch.tensor([[97,98,120]],dtype=torch.long); yp=torch.tensor([[98,99,tok.pad_token_id]],dtype=torch.long)
            padded=float(model(xp,yp)['loss'])
            pad_ignored=abs(base-padded)<1e-5
            next_logits=logits[0,-1]
            probs=torch.softmax(next_logits,dim=-1)
            vals,inds=torch.topk(probs,10)
            first_token_stats={'top10': [{'id':int(i),'decoded':tokenizer.decode([int(i)]),'p':float(v)} for v,i in zip(vals,inds)],'entropy_nats':float(-(probs*probs.clamp_min(1e-30).log()).sum()),'argmax_id':int(next_logits.argmax()),'argmax_decoded':tokenizer.decode([int(next_logits.argmax())]),'the_byte_ids':tokenizer.encode('the'),'logit_the_bytes':[float(next_logits[i]) for i in tokenizer.encode('the')]}
            regimes=[]
            for top_k,temp in [(1,.7),(1,1.),(1,1.3),(10,1.),(50,1.),(None,1.)]:
                torch.manual_seed(20261219)
                out=model.generate(x,max_new_tokens=96,temperature=temp,top_k=top_k,eos_token_id=tokenizer.eos_token_id)
                gen=out[0,len(ids):].tolist(); text=tokenizer.decode(gen)
                words=re.findall(r"[a-z0-9']+",text.lower()); cnt=Counter(words)
                regimes.append({'top_k':top_k,'temperature':temp,'generated_ids':gen,'text':text,'utf8_replacement_count':text.count('\ufffd'),'token_count':len(words),'unique_word_types':len(set(words)),'top_word':cnt.most_common(1),'top_word_fraction':cnt.most_common(1)[0][1]/len(words) if words else 0,'eos_generated':tok.eos_token_id in gen})
        report['checkpoints'][path.name]={'sha256':sha(path),'model_config':c['config'],'tokenizer_config':c.get('tokenizer_config',{'type':'byte (legacy default)'}),'checkpoint_training_steps':c.get('training_steps'),'best_validation_loss':c.get('best_validation_loss'),'causal_mask_future_independence':causal,'pad_target_ignored_loss_check':{'base_loss':base,'padded_loss':padded,'passed':pad_ignored},'next_byte_distribution':first_token_stats,'same_prompt_sampling_sweep':regimes}
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    else: print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__': main()

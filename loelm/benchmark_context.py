"""Read-only CPU feasibility probe (one forward/backward; no optimizer step/save)."""
from __future__ import annotations
import argparse,json,time,subprocess,sys
import torch
from model import LoeLM,LoeLMConfig


def probe(vocab_size:int,seq:int,batch:int,dim:int,layers:int,heads:int,device:str='cpu') -> dict:
    if device=='cpu': torch.set_num_threads(1)
    pad=0
    model=LoeLM(LoeLMConfig(vocab_size=vocab_size,max_sequence_length=seq,
        embedding_dimension=dim,attention_heads=heads,transformer_layers=layers,
        dropout=0.0,pad_token_id=pad)).to(device)
    x=torch.randint(3,vocab_size,(batch,seq),device=device)
    y=torch.randint(3,vocab_size,(batch,seq),device=device)
    start=time.perf_counter(); out=model(x,y); out['loss'].backward(); seconds=time.perf_counter()-start
    hwm=next((line.split(':',1)[1].strip() for line in open('/proc/self/status') if line.startswith('VmHWM:')),None)
    return {'batch':batch,'sequence_length':seq,'vocab_size':vocab_size,'layers':layers,'dimension':dim,
      'parameters':model.count_parameters(),'loss':float(out['loss'].detach()),'forward_backward_seconds':seconds,
      'process_peak_rss':hwm,'saved_checkpoint':False,'optimizer_step':False}


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--vocab-size',type=int,default=2048); ap.add_argument('--lengths',type=int,nargs='+',default=[128,256,512]); ap.add_argument('--batch-size',type=int,default=4); ap.add_argument('--dimension',type=int,default=64); ap.add_argument('--layers',type=int,default=2); ap.add_argument('--heads',type=int,default=4); a=ap.parse_args()
    if len(a.lengths)>1:
        results=[]
        for seq in a.lengths:
            cmd=[sys.executable,__file__,'--vocab-size',str(a.vocab_size),'--lengths',str(seq),
                 '--batch-size',str(a.batch_size),'--dimension',str(a.dimension),
                 '--layers',str(a.layers),'--heads',str(a.heads)]
            child=subprocess.run(cmd,check=True,capture_output=True,text=True)
            results.append(json.loads(child.stdout)[0])
    else:
        results=[probe(a.vocab_size,a.lengths[0],a.batch_size,a.dimension,a.layers,a.heads)]
    print(json.dumps(results,indent=2))
if __name__=='__main__':main()

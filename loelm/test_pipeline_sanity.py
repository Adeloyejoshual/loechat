"""In-memory synthetic overfit check; never writes a checkpoint or uses repo data."""
import random
import unittest
import torch
from finetune import collate_examples, encode_instruction
from model import LoeLM,LoeLMConfig
from tokenizer import LoeLMTokenizer


class PipelineLearningSanity(unittest.TestCase):
    def test_tiny_controlled_sft_memorizes_two_answers_and_eos(self):
        torch.manual_seed(31); torch.set_num_threads(1)
        tok=LoeLMTokenizer()
        rows=[{'prompt':'User: A?\nAssistant:','response':'x'},
              {'prompt':'User: B?\nAssistant:','response':'y'}]
        model=LoeLM(LoeLMConfig(max_sequence_length=48,embedding_dimension=24,
            attention_heads=4,transformer_layers=1,dropout=0.0)).cpu()
        opt=torch.optim.AdamW(model.parameters(),lr=0.015)
        batch=collate_examples(rows,tok,48,torch.device('cpu'),dynamic_padding=True)
        before=float(model(batch[0],batch[1],loss_mask=batch[2])['loss'].detach())
        for _ in range(280):
            model.train(); opt.zero_grad(set_to_none=True)
            loss=model(batch[0],batch[1],loss_mask=batch[2])['loss']
            loss.backward(); opt.step()
        model.eval()
        after=float(model(batch[0],batch[1],loss_mask=batch[2])['loss'].detach())
        self.assertLess(after,before*0.1)
        generated=[]
        with torch.inference_mode():
            for prompt in ('User: A?\nAssistant:','User: B?\nAssistant:'):
                ids=tok.encode(prompt,add_bos=True)
                out=model.generate(torch.tensor([ids]),max_new_tokens=8,top_k=1,eos_token_id=tok.eos_token_id)
                new=out[0,len(ids):].tolist(); generated.append((tok.decode(new),tok.eos_token_id in new))
        self.assertEqual([x[0] for x in generated],['x','y'])
        self.assertEqual([x[1] for x in generated],[True,True])

    def test_unseen_prompt_format_keeps_role_boundary_and_assistant_only_targets(self):
        tok=LoeLMTokenizer()
        x,y,mask=encode_instruction('A different held-out question','answer',tok,48)
        first_target=mask.index(1.0)
        decoded=tok.decode(x[1:first_target+1])
        self.assertTrue(decoded.endswith('Assistant:'))
        self.assertEqual(mask[-len(tok.encode('answer'))-1:], [1.0]*(len(tok.encode('answer'))+1))
        self.assertEqual(y[-1],tok.eos_token_id)

if __name__=='__main__': unittest.main()

"""Fit standard sigmoid DPO on self-sampled pairs using a frozen SFT reference adapter."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from grpo import load_rows, PARENT_SHA
from preferences import choose, classify

def paired_rows(directory, data):
    rows = load_rows(data)
    gold = [json.loads(chat[2]['content']) for chat in json.loads(data.read_bytes())]
    tickets = {}
    for file in sorted(directory.glob('samples-*.jsonl')):
        for group in map(json.loads,file.read_text('utf8').splitlines()):
            key = group['ticket'], group['block']
            assert key not in tickets and len(group['samples']) == 4
            row = rows[key[0]]
            for sample in group['samples']:
                assert sample['kind'] == classify(sample['text'],json.loads(row['receipt']),json.loads(row['target']),gold[key[0]])
            tickets[key] = group['samples']
    assert set(tickets) == {(i,b) for i in range(256) for b in (0,1)}
    pairs = []
    for i,row in enumerate(rows):
        pair = choose(tickets[i,0]+tickets[i,1])
        if pair:
            pos,neg = pair
            pairs.append(dict(ticket=i,family=row['family'],prompt=row['prompt'],chosen=[dict(role='assistant',content=pos['text'])],
                              rejected=[dict(role='assistant',content=neg['text'])],error=neg['kind']))
    return pairs

def main():
    import torch
    from transformers import AutoTokenizer,AutoModelForCausalLM,set_seed
    from peft import PeftModel
    from datasets import Dataset
    from trl import DPOTrainer,DPOConfig
    ap=argparse.ArgumentParser()
    for key in ('base','parent','data','out','samples'):
        ap.add_argument('--'+key,type=Path,required=True)
    ap.add_argument('--phase',choices=['smoke','train'],required=True)
    a=ap.parse_args()
    assert hashlib.sha256((a.parent/'adapter_model.safetensors').read_bytes()).hexdigest()==PARENT_SHA
    pairs=paired_rows(a.samples,a.data)
    a.out.mkdir(exist_ok=True)
    (a.out/'pairs.json').write_text(json.dumps(pairs,ensure_ascii=False),encoding='utf8')
    if len(pairs)<40 or len({v['family'] for v in pairs})<3:
        print('Insufficient pairs',len(pairs),flush=True)
        return
    out=a.out/a.phase
    out.mkdir(exist_ok=True)
    set_seed(4313)
    tok=AutoTokenizer.from_pretrained(a.base)
    base=AutoModelForCausalLM.from_pretrained(a.base,torch_dtype=torch.float32,attn_implementation='sdpa')
    model=PeftModel.from_pretrained(base,a.parent,is_trainable=True)
    model.load_adapter(str(a.parent),adapter_name='reference',is_trainable=False)
    model.set_adapter('default')
    model.config.use_cache=False
    data=Dataset.from_list([{k:v[k] for k in ('prompt','chosen','rejected')} for v in pairs])
    cfg=DPOConfig(output_dir=str(out/'state'),learning_rate=5e-6,beta=.1,loss_type='sigmoid',lr_scheduler_type='constant',
                  num_train_epochs=1,max_steps=1 if a.phase=='smoke' else -1,per_device_train_batch_size=1,gradient_accumulation_steps=4,
                  model_adapter_name='default',ref_adapter_name='reference',precompute_ref_log_probs=True,
                  max_length=1536,max_prompt_length=1280,fp16=False,bf16=False,tf32=False,gradient_checkpointing=True,
                  gradient_checkpointing_kwargs={'use_reentrant':False},seed=4313,data_seed=4313,logging_steps=1,
                  save_strategy='no',report_to='none')
    trainer=DPOTrainer(model=model,args=cfg,processing_class=tok,train_dataset=data)
    before={n:p.detach().cpu().clone() for n,p in model.named_parameters() if 'lora_' in n}
    batch=next(iter(trainer.get_train_dataloader()))
    with torch.no_grad():
        init=trainer.concatenated_forward(model,batch)
        ref=trainer.compute_ref_log_probs(batch)
        diff=max((init[k]-v).abs().max().item() for k,v in zip(('chosen_logps','rejected_logps'),ref))
        assert diff<.001,diff
    assert all('.default.' in n for n,p in model.named_parameters() if p.requires_grad)
    trainer.train()
    ds={n:(p.detach().cpu()-before[n]).abs().max().item() for n,p in model.named_parameters() if n in before}
    delta=max(v for n,v in ds.items() if '.default.' in n)
    assert max(v for n,v in ds.items() if '.reference.' in n)==0 and math.isfinite(delta) and delta>0
    assert trainer.state.global_step==(1 if a.phase=='smoke' else math.ceil(len(pairs)/4))
    model.save_pretrained(out/'adapter',selected_adapters=['default'])
    # Check the saved policy can be reconstructed independently from the base and adapter.
    model.eval()
    probe=tok('记录',return_tensors='pt').input_ids.to(model.device)
    with torch.no_grad():
        expected=model(probe).logits[:,-1].clone()
        reloaded=PeftModel.from_pretrained(model.unload(),str(out/'adapter')).eval()
        assert torch.allclose(expected,reloaded(probe).logits[:,-1],atol=.002,rtol=.001)
    (out/'manifest.json').write_text(json.dumps(dict(phase=a.phase,updates=trainer.state.global_step,pairs=len(pairs),
        seed=4313,parent=PARENT_SHA,initial_logp_diff=diff,ref_delta=0,policy_delta=delta,history=trainer.state.log_history,
        peak_bytes=torch.cuda.max_memory_allocated()),allow_nan=False))

if __name__=='__main__':
    main()

"""Collect and label independent four-completion draws from the frozen 4309 policy."""
import argparse
import hashlib
import json
import random
import time
from pathlib import Path
from grpo import PARENT_SHA, load_rows
from reward import deliver, encoded

def classify(text, receipt, target, gold):
    try:
        plan = json.loads(text)
    except ValueError:
        return 'invalid_json'
    try:
        value = deliver(plan, receipt)['result']
    except (ValueError, KeyError, TypeError):
        return 'invalid_plan'
    if encoded(value) == encoded(target):
        return 'exact' if encoded(plan) == encoded(gold) else 'same_value_other_plan'
    if plan['op'] == 'abstain':
        return 'wrong_mode' if gold['op'] == 'abstain' else 'unnecessary_abstention'
    return 'wrong_execution' if gold['op'] == 'abstain' else 'wrong_value'

def choose(samples):
    positive = next((s for s in samples if s['kind'] == 'exact'), None)
    for kind in ('wrong_execution','wrong_value','unnecessary_abstention','wrong_mode','invalid_plan','invalid_json'):
        negative = next((s for s in samples if s['kind'] == kind), None)
        if positive and negative:
            return positive, negative
    return None

def main():
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, set_seed
    from peft import PeftModel
    parser = argparse.ArgumentParser()
    for key in ('base','parent','data','out'):
        parser.add_argument('--'+key, required=True, type=Path)
    for key in ('rank','world'):
        parser.add_argument('--'+key, required=True, type=int)
    a = parser.parse_args()
    assert hashlib.sha256((a.parent/'adapter_model.safetensors').read_bytes()).hexdigest() == PARENT_SHA
    rows = load_rows(a.data)
    chats = json.loads(a.data.read_bytes())
    gold = [json.loads(c[2]['content']) for c in chats]
    tok = AutoTokenizer.from_pretrained(a.base)
    model = PeftModel.from_pretrained(AutoModelForCausalLM.from_pretrained(a.base,torch_dtype=torch.float32,attn_implementation='sdpa'),a.parent).to('cuda').eval()
    rng = random.Random(4313)
    grouped = [[i for i,r in enumerate(rows) if r['family']==k] for k in sorted({r['family'] for r in rows})]
    for g in grouped:
        rng.shuffle(g)
    order = []
    while any(grouped):
        for g in grouped:
            if g:
                order.append(g.pop())
    a.out.mkdir(exist_ok=True,parents=True)
    path = a.out/f'samples-{a.rank}.jsonl'
    seen = {(r['ticket'],r['block']) for r in map(json.loads,path.read_text().splitlines())} if path.exists() else set()
    with path.open('a',encoding='utf8') as f, torch.inference_mode():
        for block in (0,1):
            start = time.monotonic()
            for j,i in enumerate(order):
                if j % a.world != a.rank or (i,block) in seen:
                    continue
                r = rows[i]
                seed = 4313000 + 2*i + block
                set_seed(seed)
                x = tok.apply_chat_template(r['prompt'], tokenize=True,add_generation_prompt=True,return_tensors='pt').to('cuda')
                y = model.generate(x,attention_mask=torch.ones_like(x),do_sample=True,temperature=.9,top_p=.95,top_k=0,max_new_tokens=128,num_return_sequences=4,pad_token_id=tok.pad_token_id)
                samples = []
                for ids in y[:,x.shape[1]:].tolist():
                    if tok.eos_token_id in ids:
                        ids = ids[:ids.index(tok.eos_token_id)+1]
                    text = tok.decode(ids,skip_special_tokens=True)
                    kind = classify(text,json.loads(r['receipt']),json.loads(r['target']),gold[i])
                    samples.append(dict(text=text,tokens=len(ids),kind=kind,correct=kind in ('exact','same_value_other_plan')))
                f.write(json.dumps(dict(ticket=i,block=block,seed=seed,family=r['family'],samples=samples),ensure_ascii=False)+'\n')
                f.flush()
                if j in range(32-a.world,32) and block==0:
                    print('pilot seconds for first 32 tickets, shard',a.rank,time.monotonic()-start,flush=True)

if __name__=='__main__':
    main()

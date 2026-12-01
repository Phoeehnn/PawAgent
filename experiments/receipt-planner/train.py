import argparse,hashlib,json,random,time
from pathlib import Path
REV='989aa7980e4cf806f80c7fef2b1adb7bc71aa306'
def train(args):
    import torch,transformers,peft
    from transformers import AutoModelForCausalLM,AutoTokenizer
    from peft import get_peft_model,LoraConfig,PeftModel
    start=time.time()
    base=args.base;out=args.out;out.mkdir(parents=True,exist_ok=False)
    random.seed(args.seed);torch.manual_seed(args.seed);torch.cuda.manual_seed_all(args.seed)
    tok=AutoTokenizer.from_pretrained(base)
    m=AutoModelForCausalLM.from_pretrained(base,torch_dtype=torch.float32,attn_implementation='sdpa').to('cuda:0')
    m.config.use_cache=False
    model=get_peft_model(m,LoraConfig(r=8,lora_alpha=16,lora_dropout=.05,target_modules=['q_proj','v_proj'],task_type='CAUSAL_LM',bias='none'))
    params=[p for p in model.parameters() if p.requires_grad]
    assert len(params)==28*4 and all('lora_' in n for n,p in model.named_parameters() if p.requires_grad)
    data=json.loads(args.data.read_text('utf8'))
    assert len(data)==256
    ex=[]
    for item in data:
        pre=tok.apply_chat_template(item[:2],add_generation_prompt=True,tokenize=True)
        seq=tok.apply_chat_template(item,add_generation_prompt=False,tokenize=True)
        assert seq[:len(pre)]==pre and len(seq)<=1024
        suffix=seq[len(pre):];assert json.loads(tok.decode(suffix,skip_special_tokens=True).strip())==json.loads(item[2]['content'])
        ex.append((seq,[-100]*len(pre)+suffix))
    opt=torch.optim.AdamW(params,lr=1e-4); losses=[];updates=0
    for ep in range(2):
        order=list(range(256));random.shuffle(order)
        model.train();opt.zero_grad(set_to_none=True)
        for j,k in enumerate(order,1):
            seq,labels=ex[k]
            x=torch.tensor([seq],device='cuda:0');y=torch.tensor([labels],device='cuda:0')
            loss=model(input_ids=x,labels=y).loss
            assert torch.isfinite(loss)
            (loss/8).backward();losses.append(float(loss.detach()))
            if j%8==0:
                norm=torch.nn.utils.clip_grad_norm_(params,1.0)
                assert torch.isfinite(norm) and norm>0
                opt.step();opt.zero_grad(set_to_none=True);updates+=1
        print(('epoch',ep+1,'steps',updates,'last mean loss',sum(losses[-8:])/8), flush=True)
    assert updates==64
    paths=out/'adapter';model.save_pretrained(paths)
    model.eval();x=torch.tensor([ex[0][0][:64]],device='cuda:0')
    with torch.no_grad():
        trained=model(input_ids=x).logits[0,-1].float()
        with model.disable_adapter(): original=model(input_ids=x).logits[0,-1].float()
        delta=(trained-original).abs().max().item()
        assert delta>0
        bare=model.unload()
        reloaded=PeftModel.from_pretrained(bare,paths).eval()
        again=reloaded(input_ids=x).logits[0,-1].float()
        assert torch.allclose(again,trained,atol=.002,rtol=.001)
    manifest=dict(phase='train',seed=args.seed,revision=REV,gpu=torch.cuda.get_device_name(0),allocated_cards=torch.cuda.device_count(),updates=updates,
                  tokenizer_sha=hashlib.sha256((base/'tokenizer.json').read_bytes()).hexdigest(),template_sha=hashlib.sha256(tok.chat_template.encode()).hexdigest(),
                  trainable=sum(p.numel() for p in params),losses=losses,delta=delta,peak=torch.cuda.max_memory_allocated(),torch=torch.__version__,transformers=transformers.__version__,peft=peft.__version__,elapsed_seconds=time.time()-start)
    (out/'manifest.json').write_text(json.dumps(manifest))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('base','out','data'):p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--seed',type=int,required=True)
    train(p.parse_args())

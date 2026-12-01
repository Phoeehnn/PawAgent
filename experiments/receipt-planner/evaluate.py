"""Evaluate one adapter through a loopback llama-server, or replay the archived plans."""
import argparse,json,sys,urllib.request
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from reward import deliver,encoded
def read(p):return json.loads(p.read_text('utf8'))
def grade(panel,plans):
    assert set(plans)=={r['id'] for r in panel}
    records={}
    for r in panel:
        i=r['id'];p=plans[i];g=r['gold'];negative=g['plan']['op']=='abstain'
        try:v=deliver(p,r['receipt'])['result']
        except (ValueError,KeyError,TypeError):v=None
        records[i]=dict(plan=p,value=v,negative=negative,correct=encoded(v)==encoded(g['result']),
                        exact=encoded(p)==encoded(g['plan']),wrong_execution=negative and v is not None and not isinstance(v,dict))
    return records
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--output',type=Path)
    ap.add_argument('--plans-output',type=Path,help='Write candidate plans keyed by ticket for paired scoring')
    ap.add_argument('--legacy',action='store_true',help='Use the frozen 32-ticket regression requests')
    ap.add_argument('--port',type=int,default=18977)
    args=ap.parse_args()
    if args.legacy:
        panel=read(D/'results/day/legacy-panel.json')
        plans={'4309':read(D/'results/day/legacy-4309.json')}
    else:
        panel=read(D/'panel.json');plans=read(D/'reference.json')
    if args.output or args.plans_output:
        outputs={};opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for r in panel:
            p=r['rule']
            if r['request'] is not None:
                req=urllib.request.Request(f'http://127.0.0.1:{args.port}/v1/chat/completions',json.dumps(r['request']).encode(),{'Content-Type':'application/json','Authorization':'Bearer local-only'})
                with opener.open(req,timeout=900) as resp:choice=json.load(resp)['choices'][0]
                try:p=json.loads(choice['message']['content']) if choice['finish_reason']=='stop' else None
                except ValueError:p=None
            outputs[r['id']]=p
        plans['candidate']=outputs
        if args.plans_output:
            with args.plans_output.open('x',encoding='utf8') as f:json.dump(outputs,f,ensure_ascii=False,indent=2)
    scores={a:grade(panel,v) for a,v in plans.items()}
    negatives=sum(r['gold']['plan']['op']=='abstain' for r in panel)
    for a,rs in scores.items():print(a,sum(r['correct'] and not r['negative'] for r in rs.values()),f'/{len(panel)-negatives}',sum(r['correct'] and r['negative'] for r in rs.values()),f'/{negatives}')
    if args.output:
        with args.output.open('x',encoding='utf8') as f:json.dump(scores,f,ensure_ascii=False,indent=2)
if __name__=='__main__':main()

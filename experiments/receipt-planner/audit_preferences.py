"""Re-score sampled outputs and probe accidental reward with alternate numeric receipts."""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path
import random
from dpo import paired_rows
from grpo import load_rows
from reward import deliver,encoded

def probe(ticket, plan, gold, receipt):
    rng=random.Random(4313+ticket)
    for k in range(32):
        rows=[dict(row) for row in receipt]
        if gold['op']!='lookup':
            rng.shuffle(rows)
        for j,row in enumerate(rows):
            old=row['value']
            limit=gold.get('limit',plan.get('limit',0))
            row['value']=rng.choice([limit-1,limit,limit+1,rng.randint(-30,30)])
            row['start']+=row['value']-old
            row['row']=j+1
        try:
            got=deliver(plan,rows)['result']
        except (TypeError,KeyError,ValueError):
            got=None
        expected=deliver(gold,rows)['result']
        if encoded(got)!=encoded(expected):
            return dict(probe=k,values=[(r['label'],r['value']) for r in rows],expected=expected,observed=got)
    return None

def main():
    ap=argparse.ArgumentParser()
    for key in ('data','samples','out'):ap.add_argument('--'+key,required=True,type=Path)
    a=ap.parse_args()
    rows=load_rows(a.data);chats=json.loads(a.data.read_bytes())
    pairs=paired_rows(a.samples,a.data)
    counts=Counter();groups=defaultdict(list);tokens=0;other=[];positive=[]
    for path in sorted(a.samples.glob('samples-*.jsonl')):
        for line in path.read_text('utf8').splitlines():
            g=json.loads(line);i=g['ticket']
            for index,s in enumerate(g['samples']):
                counts[s['kind']]+=1;tokens+=s['tokens'];groups[i].append(s['correct'])
                if s['correct']:
                    positive.append(dict(ticket=i,draw=g['block']*4+index,plan=json.loads(s['text']),gold=json.loads(chats[i][2]['content'])))
                if s['kind']=='same_value_other_plan':
                    gold=json.loads(chats[i][2]['content']);plan=json.loads(s['text'])
                    other.append(dict(ticket=i,draw=g['block']*4+index,plan=plan,gold=gold,
                        witness=probe(i,plan,gold,json.loads(rows[i]['receipt']))))
    reviews=random.Random(4313).sample(other,min(20,len(other)))
    summary=dict(samples=sum(counts.values()),tokens=tokens,counts=counts,all_correct=sum(all(g) for g in groups.values()),
                 all_wrong=sum(not any(g) for g in groups.values()),mixed=sum(any(g) and not all(g) for g in groups.values()),
                 pairs=len(pairs),families=Counter(v['family'] for v in pairs),negative_types=Counter(v['error'] for v in pairs),
                 other_plan=len(other),counterexamples=sum(bool(x['witness']) for x in other),audit=reviews,
                 positive_sample=random.Random(4313).sample(positive,min(20,len(positive))))
    a.out.write_text(json.dumps(summary,indent=2,ensure_ascii=False),'utf8')
    print({k:v for k,v in summary.items() if k not in ('audit','positive_sample')})
if __name__=='__main__':main()

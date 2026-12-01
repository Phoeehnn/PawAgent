from pathlib import Path
import collections,json,sys
d=Path(__file__).resolve().parent
p=d.parents[1]
sys.path.insert(0,str(p))
from audit_preferences import probe
from reward import deliver,encoded
from grpo import load_rows
def audit(f):
    rows=load_rows(f)
    chats=json.loads(f.read_bytes())
    stats=collections.Counter();witnesses=[]
    for i,r in enumerate(rows):
        g=json.loads(chats[i][2]['content']);rec=json.loads(r['receipt']);op=g['op']
        if op=='filter':
            equiv={'lt':('le',-1),'le':('lt',1),'gt':('ge',1),'ge':('gt',-1)}
            if g['cmp'] in equiv:
                cmp,offset=equiv[g['cmp']];alt=dict(g,cmp=cmp,limit=g['limit']+offset)
                stats['equivalent_controls']+=1
                stats['equivalent_rejected']+=bool(probe(i,alt,g,rec))
            mutants=[dict(g,cmp=k) for k in ['lt','le','gt','ge','eq'] if k!=g['cmp']]
        elif op=='sort':
            mutants=[dict(g,tie=k) for k in ['input','label_asc','label_desc'] if k!=g['tie']]+[dict(g,direction='asc' if g['direction']=='desc' else 'desc')]
        elif op=='lookup':mutants=[dict(g,key=r['label']) for r in rec if r['label']!=g['key']][:2]
        else:continue
        for m in mutants:
            stats['mutants']+=1
            if encoded(deliver(m,rec)['result'])!=encoded(deliver(g,rec)['result']):continue
            stats['original_false_positive']+=1
            w=probe(i,m,g,rec)
            if w:
                stats['witness_found']+=1
                witnesses.append(dict(ticket=i,mutant=m,gold=g,witness=w))
    panel=json.loads((p/'panel.json').read_text('utf8'));r=next(r for r in panel if r['id']=='Z64')
    m=json.loads((p/'reference.json').read_text('utf8'))['4309']['Z64']
    z=probe(998877,m,r['gold']['plan'],r['receipt'])
    assert z and stats['equivalent_rejected']==0
    return dict(stats=stats,examples=witnesses,z64=z)

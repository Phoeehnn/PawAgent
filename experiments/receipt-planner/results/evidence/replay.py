"""Replay published strict deliveries and execute the saved planner outputs."""
from pathlib import Path
import json,sys
D=Path(__file__).resolve().parent
P=D.parents[1]
sys.path.insert(0,str(P))
from evaluate import grade,read
from reward import encoded,deliver
for name,arms in [('E',('4309','mixed')),('F',('sft','rft')),('J',('before','after'))]:
    rows=read(D/'natural.json')[name]
    assert len({r['id'] for r in rows})==len(rows)==32
    for arm in arms:
        ok=[r['id'] for r in rows if r[arm]['finished'] and encoded(r[arm]['answer'])==encoded({'result':r['gold']})]
        print(name,arm,len(ok),'/32; planner reached',sum(r[arm]['reached'] for r in rows))
for name in ['main','legacy']:
    panel=read(P/'panel.json' if name=='main' else P/'results/day/legacy-panel.json')
    scores={}
    for arm in ['4309','control','rft']:
        plans=(read(P/'reference.json')['4309'] if name=='main' else read(P/'results/day/legacy-4309.json')) if arm=='4309' else read(D/f'{name}-{arm}.json')
        scores[arm]={i for i,v in grade(panel,plans).items() if v['correct']}
        print(name,arm,len(scores[arm]),'/',len(panel))
    print('RFT vs control gains',sorted(scores['rft']-scores['control']),'losses',sorted(scores['control']-scores['rft']))
for name,steps in read(D/'steps.json').items():
    assert [r['step'] for r in steps]==list(range(1,101))
    print(name,'nonzero gradients',sum(r['grad_norm']>0 for r in steps),'zero variance groups',sum(r['frac_reward_zero_std'] for r in steps))
audit=read(D/'counterfactual.json')
print('Counterfactual audit',audit['stats'],'archived witnesses',len(audit['examples']))
import subprocess
import tempfile
from audit import audit
with tempfile.TemporaryDirectory() as tmp:
    train=Path(tmp)/'train.json'
    subprocess.run([sys.executable,str(P/'generate.py'),'--output',str(train)],check=True)
    assert encoded(audit(train))==encoded(read(D/'counterfactual.json'))
print('All counterfactual witnesses reproduced.')

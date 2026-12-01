from pathlib import Path
import random,json,sqlite3
from table_math import table_subtract
from reward import deliver
D=Path(__file__).resolve().parent
def save(p,x): p.write_text(json.dumps(x,ensure_ascii=False,indent=2),'utf8')
def read(p): return json.loads(p.read_text('utf8'))
def example(rng,idx,scene,pattern,spec):
    op,*args=spec.split()
    labels=[f'{rng.choice("ABCDEFGHJKMNPQRSTUVWXYZ")}{rng.randrange(100,999)}-{z}' for z in rng.sample(range(10,98),rng.randrange(4,8))]
    key=rng.choice(labels)
    if op in ('lt','le','gt','ge','eq'):
        n=int(args[0]);plan={'op':'filter','cmp':op,'limit':n}
        values=[n,n+1,n-1,n]+[n+rng.randint(-5,5) for _ in labels[4:]]
    elif op in ('asc','desc'):
        plan={'op':'sort','direction':op,'tie':args[0],'take':None if args[1]=='all' else int(args[1])}
        top=rng.randint(2,14);values=[top]*3+[top+(-2 if op=='desc' else 2)]*(len(labels)-3)
    else:
        values=rng.sample(range(-6,17),len(labels))
        if op=='sum':plan={'op':'sum'}
        elif op in ('id','first','last'):
            key={'first':labels[0],'last':labels[-1]}.get(op,key)
            plan={'op':'lookup','key':key}
        else:plan={'op':'abstain','mode':op}
    rng.shuffle(values)
    raw=[{'名签':tag,'登记':20+v+j,'核销':20+j} for j,(tag,v) in enumerate(zip(labels,values))]
    receipt=table_subtract(raw,dict(start_column='登记',subtract_columns=['核销'],label_column='名签'))
    t=dict(id=idx,scene=scene,text=pattern.replace('@',key),raw=raw,receipt=receipt)
    # Independent SQL oracle from the raw columns.
    db=sqlite3.connect(':memory:');db.execute('create table stock(i integer,key text,v integer)')
    db.executemany('insert into stock values(?,?,?)',[(i,r['名签'],r['登记']-r['核销']) for i,r in enumerate(raw,1)])
    sql='select i,key,v from stock';bind=[]
    if op in ('lt','le','gt','ge','eq'):
        sql+=' where v '+dict(lt='<',le='<=',gt='>',ge='>=',eq='=')[op]+' ? order by i';bind=[n]
    elif op in ('asc','desc'):
        sql+=' order by v '+op+', '+dict(input='i',label_asc='key asc',label_desc='key desc')[args[0]]
        if plan['take'] is not None:sql+=' limit ?';bind=[plan['take']]
    elif plan['op']=='lookup':sql+=' where key=?';bind=[key]
    sel=db.execute(sql,bind).fetchall();db.close()
    rows=[x[0] for x in sel];result=[x[1] for x in sel]
    if op=='sum':result=sum(x[2] for x in sel)
    elif plan['op']=='lookup':result=sel[0][2]
    elif plan['op']=='abstain':result={'action':op};rows=[]
    assert deliver(plan,receipt)==dict(result=result,rows=rows)
    return t,dict(plan=plan,rows=rows,result=result)

def messages(t):
    return [dict(role='system',content=(D/'system.txt').read_text('utf8')),dict(role='user',content=t['scene']+'工单：'+t['text']+'\n工具回执：'+json.dumps(t['receipt'],ensure_ascii=False,separators=(',',':')))]

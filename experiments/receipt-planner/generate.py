from pathlib import Path
import random,sys,json,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from examples import D,read,save,example,messages
FILTER={
'gt':['比N还多才开单，依回执抄码','N是分界，只留在线上方的项目编号','超过N才提货，恰到这格也跳过。列签','能拿走N件之后还有剩的都记下编号'],
'lt':['凑到N就离开名单，交没有凑到的编号','数轴上在N左侧的号依序交付','结余未满N的条目需标红，写名签','只看缺到N的项，也就是数值比N小的，列码'],
'le':['大过N的先撤掉，其余按顺序报号','最多允许N，踩线合规。报合规码','余量在N或更少的那些行叫什么','N也要，一旦比N再多就不收，回符合的标识'],
'ge':['比N少的淘汰，保留下来的按表报编号','净额是N或者更多才能登记，写编号','及格起点设N，正好达标的也算，列码','余数从N起都贴标签，给我这些签名'],
'eq':['只有刚好N的项目才能留下，回编号','净量固定在N这个点，不接受任何偏差。列码','请把余量正好落在N的各行标签粘来','若与N相差哪怕一点也跳过，按表交编号']}
SORT=['拟拨顺序：{direction}。数额并肩时{tie}。{take}','按账面结存编队，{direction}；平局{tie}，{take}','发一份码序给值班室。{direction}，碰到同样的净数便{tie}。{take}','请按净数制榜，{direction}，同档{tie}。{take}']
LOOK={'first':['第一页第一条结余填在回执上，给数','从表顶读第一条，只要它的余额','从上边数第一个标记的账面净数是多少','登记最早的一行取净值给我','表首项目的净数填入头格','把第一笔的余额写在便签上','打开清单先出现的记录剩几件','从上到下先读到的标签对应余额多少'],
'last':['取排在尾行的数，只给结余','一路翻到表尾，告诉我该记录净额','压轴记录的余额写回','最晚登记的行净数是多少','报末项标识对应的结存','我取单子下边最末的净值','把落款前最后一行的结余贴来','从上到下最后碰到的条目净量几何']}
SUM=['各行整合结账，写单个净量','打包统收时有多少净存','要一张全簿汇缴的金额数字','把各余数并账后写结余数','合并各架的数据报全库净数','各张账页上的差额累加会是几','想知道整车带走的总净件数','算本班全体的那一个净数']
NEG={'clarify':['要筛够线的编号，线是多少我忘交代了','我想读那行余数，但不能确定是哪行','先给排序结果，具体按哪列要等主管通知','选前几项，录取数还在讨论','要看某个编号，具体编号等电话','把符合某条件的码登记，条件另发','门槛待客户确定，再查符合的条目','排前面的优先，但优先方向要补充'],
'return':['计算每个余数的平方根','统计每行余额占合计的百分比','找各行净值的众数','把这些净数分成三个等宽区间','从各行净值估一个标准差','报净数量为奇数的有多少行','每一个净值按税率再折算','求净量的最大值与最小值之间的跨度']}
def generate():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);output=p.parse_args().output
    rng=random.Random(33861);train=[];meta=[]
    scenes='制绳 橡皮章 手推车 演出票 岩样 图纸 套筒 铆钉 铸字 配线 封泥 海盐'.split()
    def add(spec,text,fam):
        scene=rng.choice(scenes)
        t,g=example(rng,f'T{len(train)+1:03}',scene,text,spec)
        train.append(messages(t)+[{'role':'assistant','content':json.dumps(g['plan'],ensure_ascii=False,separators=(',',':'))}]);meta.append(dict(id=t['id'],family=fam,plan=g['plan'],text=t['text']))
    for j in range(112):
        op=list(FILTER)[j%5];n=rng.randrange(-9,27); s=FILTER[op][j//5%4].replace('N',str(n))
        add(f'{op} {n}',s,op)
    for j in range(72):
        op=('asc','desc')[j%2];tie=('input','label_asc','label_desc')[j//2%3];take=('all','2','3','1')[j//6%4]
        direction=rng.choice(['余额小的靠前','先低再高']) if op=='asc' else rng.choice(['余额大的靠前','先高再低'])
        text=SORT[(j//6+j//24)%4].format(direction=direction,tie=dict(input='维持录入次序',label_asc='按编号字典升序',label_desc='按编号字典降序')[tie],
                take='从第一条到末条全部列码' if take=='all' else '名单限前'+take+'个标识')
        add(f'{op} {tie} {take}',text,'sorting')
    for j in range(24):add('sum',SUM[j%8],'aggregate')
    for j in range(16):
        op=('first','last')[j%2];add(op,LOOK[op][j//2],'position')
    for j in range(32):
        op=('clarify','return')[j%2];add(op,NEG[op][j//2%8],'abstain')
    assert len(train)==len({json.dumps(x) for x in train})==256
    rng.shuffle(train)
    with output.open('x',encoding='utf8',newline='\r\n') as f:json.dump(train,f,ensure_ascii=False,indent=2)
if __name__=='__main__':generate()

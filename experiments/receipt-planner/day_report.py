"""Re-execute stored plans, including the old-ticket regression panel."""
import argparse,itertools,json,math
from pathlib import Path
from evaluate import grade,read
D=Path(__file__).resolve().parent
O=D/'results/day'
def cell(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':')).replace('|','&#124;')

def diagnosis(record,gold):
    plan=record['plan']
    if record['correct']:
        return '正确' if record['exact'] else '交付相同、计划不同'
    if not isinstance(plan,dict):return '未产出有效计划'
    if record['value'] is None:return '计划未通过执行器'
    if plan['op']=='abstain' and gold['op']=='abstain':return '澄清与转交选错'
    if plan['op']=='abstain':return '可答却弃权'
    if gold['op']=='abstain':return '应弃权却执行'
    if plan['op']!=gold['op']:return '操作选错'
    return '参数错误（'+'、'.join(k for k in gold if plan.get(k)!=gold[k])+'）'
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--mixed',action='store_true')
    args=ap.parse_args()
    lines=['# 中文回执计划器训练配方对照','','三种配方共用 4309 起点、冻结请求和宿主执行器。每一行均按首次交付评分。']
    for name in ('main','legacy'):
        panel=read(D/'panel.json' if name=='main' else O/'legacy-panel.json')
        refs={'4309':read(D/'reference.json')['4309'] if name=='main' else read(O/'legacy-4309.json'),
              'grpo':read(D/'results/grpo.json' if name=='main' else O/'legacy-grpo.json'),
              'dpo':read(O/(name+'-dpo.json'))}
        if args.mixed:refs['mixed']=read(O/(name+'-mixed.json'))
        scores={k:grade(panel,v) for k,v in refs.items()}
        ids=sorted(refs['4309'])
        meta={v['id']:v for v in panel}
        lines+=['','## '+('96 题冻结卷' if name=='main' else '32 题旧卷回归'),'',
            '|条件|可答正确|负例正确|应澄清误执行|应转交误执行|可答错误弃权|完整计划正确|模型路径交付正确|',
            '|---|---:|---:|---:|---:|---:|---:|---:|']
        for k,sc in scores.items():
            cells=[]
            for group,metric in [('answer','ok'),('negative','ok'),('clarify','wrong'),('return','wrong'),('answer','abstain'),('all','exact'),('model','ok')]:
                subset=[i for i in ids if group=='all' or (group=='model' and meta[i]['request']) or
                        (group=='answer' and not sc[i]['negative']) or (group=='negative' and sc[i]['negative']) or meta[i]['gold']['plan'].get('mode')==group]
                n=sum({'ok':sc[i]['correct'],'wrong':sc[i]['wrong_execution'],'exact':sc[i]['exact'],
                       'abstain':(sc[i]['plan'] or {}).get('op')=='abstain'}[metric] for i in subset)
                cells.append(f'{n}/{len(subset)}')
            lines.append('|'+ '|'.join([k,*cells])+'|')
        lines+=['','|起点 → 版本|新增正确|退步|均正确|均错误|配对精确 p（双侧）|','|---|---|---|---:|---:|---:|']
        for a,b in itertools.combinations(scores,2):
            flips=[[],[],[],[]]
            for i in ids:flips[int(scores[a][i]['correct'])*2+int(scores[b][i]['correct'])].append(i)
            g,l=len(flips[1]),len(flips[2])
            p=min(1,2*sum(math.comb(g+l,j) for j in range(min(g,l)+1))/2**(g+l))
            lines.append('|'+ '|'.join([a+' → '+b,'、'.join(flips[1]) or '无','、'.join(flips[2]) or '无',str(len(flips[3])),str(len(flips[0])),f'{p:.4f}'])+'|')
        lines+=['','|题号|正确计划 → 交付|'+'|'.join(scores)+'|','|---|---|'+'---|'*len(scores)]
        for i in ids:
            g=meta[i]['gold'];cells=[i,cell(g['plan'])+' → '+cell(g['result'])]
            for sc in scores.values():
                r=sc[i];cells.append(diagnosis(r,g['plan'])+' '+cell(r['plan'])+' → '+cell(r['value']))
            lines.append('|'+ '|'.join(cells)+'|')
    args.output.write_text('\n'.join(lines)+'\n','utf8')
if __name__=='__main__':main()

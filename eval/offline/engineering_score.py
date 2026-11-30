"""Re-score frozen per-ticket delivery projections with the Python standard library."""
import json
from pathlib import Path

def summarize(data):
    output={}
    for group,items in data.items():
        arms=list(next(iter(items.values()))['arms'])
        passed={arm:set() for arm in arms}
        for i,row in items.items():
            if set(row['arms'])!=set(arms):raise ValueError(f'Missing condition: {group}/{i}')
            for arm,observed in row['arms'].items():
                if observed.get('path_ok',True) and not observed.get('error') and json.dumps(observed['value'],sort_keys=True)==json.dumps(row['expected'],sort_keys=True):
                    passed[arm].add(i)
        first,last=passed[arms[0]],passed[arms[-1]]
        output[group]=dict(n=len(items),correct={a:len(s) for a,s in passed.items()},
                           gains=sorted(last-first),losses=sorted(first-last))
    return output

if __name__=='__main__':
    data=json.loads(Path(__file__).with_name('engineering.json').read_text('utf8'))
    print(json.dumps(summarize(data),ensure_ascii=False,indent=2))

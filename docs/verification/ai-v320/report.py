"""Recompute the paired, same-decision run separately from the AI policy change."""
from pathlib import Path
from statistics import median
import json

def load(name):
    rows = list(map(json.loads, Path(__file__).with_name(name+'.jsonl').read_text().splitlines()))
    assert len(rows) == 12
    return rows

base, shared = load('original'), load('shared')
keys = ('scene','world','turn','save','draws','view')
runs = [[load(label+str(i)) for i in range(1,4)] for label in ('original','shared')]
for rows in [shared, *runs[0], *runs[1]]:
    for a,b in zip(base,rows):
        assert all(a[k]==b[k] for k in keys), (a['scene'],a['turn'],b['save'])
for name in ('_frontiers','faction_power','_priority_event','gift_space'):
    a,b = [sum(row['calls'].get(name,0) for row in group) for group in (base,shared)]
    assert b < a
    print(name,a,b)
for start,stop in ((0,4),(4,8),(8,12),(0,12)):
    for metric in ('cpu','wall'):
        a,b = [median(sum(r[metric] for r in sample[start:stop])/(stop-start)
                      for sample in group) for group in runs]
        print(start,stop,metric,round(a,4),round(b,4),round(100*(1-b/a),1))
if Path(__file__).with_name('policy.jsonl').exists():
    policy = load('policy')
    assert all((a['scene'],a['world'],a['turn'])==(b['scene'],b['world'],b['turn'])
               for a,b in zip(base,policy))
    print('duplicate missions per snapshot (peak)',max(r['duplicate'] for r in base),max(r['duplicate'] for r in policy))
    assert max(r['duplicate'] for r in policy)==0

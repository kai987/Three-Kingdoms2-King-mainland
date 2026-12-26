"""Read paired raw observations from stdin, report deviations and exclusions."""
from collections import defaultdict
from math import ceil
from pathlib import Path
from statistics import median
import json
import sys

rows = defaultdict(dict)
for line in sys.stdin:
    r = json.loads(line)
    k = r['scenario'],r['seed'],r['turn']
    assert r['trial'] not in rows[k]
    rows[k][r['trial']] = r
    assert sum(x[3] for x in r['factions'].values())==len(r['city'])
turns = int(sys.argv[1])
expected = [(p.stem,seed) for p in sorted(Path('game/data').glob('*/[0-9]*.json')) for seed in (3,2026)]
assert len(expected)==60
times = [[],[]]
max_change = [0.,0.,0.]
worst_shortage = 0
review = []
sales = [0,0]
complete = 0
for scenario,seed in expected:
    if not all(len(rows.get((scenario,seed,t),{}))==2 for t in range(1,turns+1)):
        print('incomplete',scenario,seed)
        continue
    complete+=1
    sizes = [0,0]
    hungry = [0,0]
    for t in range(1,turns+1):
        pair = rows[scenario,seed,t]
        sides = [pair[i]['factions'] for i in (0,1)]
        totals = [list(map(sum,zip(*side.values()))) for side in sides]
        for i in (0,1):
            times[i].append(pair[i]['ms'])
            sizes[i]+=totals[i][3]
            hungry[i]+=totals[i][4]
        if t==turns:
            for i in (0,1):
                sales[i]+=sum(pair[i]['oxen'].get('sold',{}).values())
        for k in ['_all',*sorted(sides[0].keys()|sides[1].keys())]:
            if k=='_all':
                a,b = totals
            elif k not in sides[0] or k not in sides[1]:
                review.append((scenario,seed,t,k,'ownership'))
                continue
            else:
                a,b = (side[k] for side in sides)
            for j,name in enumerate(('gold','grain','soldiers')):
                delta = abs(b[j]-a[j])
                if not delta:
                    continue
                if not a[j] or 100*delta > (5 if k=='_all' else 15)*a[j]:
                    review.append((scenario,seed,t,k,name,a[j],b[j]))
                if k=='_all':
                    max_change[j]=max(max_change[j],100*delta/max(1,a[j]))
    diff = 100*(hungry[1]/sizes[1]-hungry[0]/sizes[0])
    if diff>1:
        review.append((scenario,seed,'empty_pp',diff))
    worst_shortage = max(worst_shortage,diff)
print('complete',complete,'turns',turns,'paired_steps',len(times[0]))
print('maximum_abs_percent_gold_grain_soldiers',*max_change)
print('max_extra_empty_city_turn_percentage_points',worst_shortage)
print('end_year_sold_teams_control_trial',*sales)
print('review',len(review))
for record in review:
    print(*record)
if times[0]:
    for name,fn,limit in [('median',median,5),('p95',lambda a:sorted(a)[ceil(.95*len(a))-1],10)]:
        a,b = map(fn,times)
        print(name,'ms',a,b,'delta_percent',round((b/a-1)*100,3),'pass' if 100*(b-a)<=limit*a else 'stop')
from collections import Counter
print('raw_records',sum(map(len,rows.values())))
print('unpaired_steps',sorted(k for k,pair in rows.items() if len(pair)!=2))
print('review_by_metric',dict(Counter(r[4] for r in review if len(r)>4)))
print('pairs_to_review',len({(r[0],r[1]) for r in review}))
details={}
finished={}
for k,pair in rows.items():
    if True not in pair:
        continue
    r=pair[True]
    for x in r['active']+r['settlements']:
        details[k[:2]+(x['id'],)]=x
    for x in r['settlements']:
        finished[k[:2]+(x['id'],)]=x
print('trial_unique_orders',len(details),'domestic',sum(int(x['buyer']==x['seller']) for x in details.values()),
      'settled',sum(not x['returned'] for x in finished.values()),
      'returned',sum(x['returned'] for x in finished.values()),'in_transit',len(details)-len(finished))
for k,r in sorted(details.items()):
    print('order',*k,r['source'],r['target'],r.get('good') or r['cargo'][0]['good'],r['cash'])
endpoints=[pair[True] for k,pair in rows.items() if k[2]==turns and True in pair]
print('trial_production_capital',sum(e[0] for r in endpoints for e in r['stores'].values()),'positive_runs',
      sum(any(entry[0] for entry in r['stores'].values()) for r in endpoints))

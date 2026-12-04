from collections import Counter
from pathlib import Path
from statistics import median
import json, math,sys
d=Path('build/quote-study')
def read(name):return list(map(json.loads,(d/(name+'.jsonl')).read_text().splitlines()))
base,cur=read('ref'),read('verified')
assert len(base)==len(cur)==3
totals=[]
for a,b in zip(base,cur):
 assert a['checkpoint']==b['checkpoint'] and len(a['rows'])==len(b['rows'])==5
 c,n=Counter(),Counter()
 for x,y in zip(a['rows'],b['rows']):
  assert dict((k,v) for k,v in x.items() if k!='counts')==dict((k,v) for k,v in y.items() if k!='counts'),(x['turn'],y['turn'])
  c.update(x['counts']);n.update(y['counts'])
 start=a['rows'][0]['turn']-1
 totals.append(dict(start=start,orders=sum(t['order_count'] for t in a['rows']),input=a['checkpoint'],baseline=dict(c),candidate=dict(n)))
print(json.dumps(totals,indent=2))
if '--browser' in sys.argv:
 runs={name:read(name) for name in ('base1','final1','final2','base2')}
 assert all(len(rows)==3 for rows in runs.values())
 for i,r in enumerate(totals):
  sample=runs['base1'][i]
  for rows in runs.values():
   assert rows[i]['save_sha256']==r['input']
   for key in ['save_checksums','view_checksums','parity_turns']:assert rows[i][key]==sample[key]
  for label in ['base','final']:
   times=r[label+'_ms']=[runs[label+str(n)][i]['control_ms'] for n in [1,2]]
   alltimes=sorted(times[0]+times[1]);r[label+'_p50']=median(alltimes);r[label+'_p95']=alltimes[math.ceil(.95*len(alltimes))-1]
  print(r['start'],r['base_p50'],r['final_p50'],r['base_p95'],r['final_p95'])
 (d/'summary.json').write_text(json.dumps(totals,indent=2)+'\n')

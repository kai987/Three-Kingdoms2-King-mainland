import json,statistics
from pathlib import Path
d=Path('.')
def rows(name):return [json.loads(s) for s in (d / (name+'.jsonl')).read_text().splitlines()]
def report():
 a,b=rows('reference'),rows('candidate')
 assert len(a)==len(b)==4
 for orig,new in zip(a,b,strict=True):
  assert orig['checkpoint']==new['checkpoint'] and len(orig['rows'])==len(new['rows'])==5
  for x,y in zip(orig['rows'],new['rows'],strict=True):
   for k in ('turn','rng','view','save','orders','order_entries','decisions','considered'):assert x[k]==y[k],(x['turn'],k)
   assert sum(x['fresh_city'].values())-sum(y['fresh_city'].values())==y['reused']
  x,y=orig['rows'][0],new['rows'][0]
  print(x['turn']-1,x['considered'],y['reused'],sum(y['fresh_city'].values()),sum(r['order_entries'] for r in new['rows']))
if __name__=='__main__':report()

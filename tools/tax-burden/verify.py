"""Independent Python check of the archived JS results and all paired samples."""
from collections import Counter, defaultdict
import csv
import gzip
import json
from pathlib import Path
from types import SimpleNamespace

root = Path('docs/production-trade/tax-burden')


def load(name):
    return json.loads((root/(name+'.json')).read_text())


def cases(name):
    with gzip.open(root/(name+'.tsv.gz'), 'rt') as f:
        for row in csv.DictReader(f, delimiter='\t'):
            key = row.pop('date'), row.pop('key')
            yield key, {k:int(n) for k,n in row.items()}


def up(amount, batch):
    return -(-amount//batch)


plan, revision = load('plan'), load('revision')
report, comparison = load('report'), load('comparison')
source = json.loads(Path(plan['reference']).read_text())['starts']
raw = load('openings')
cities = {(c['date'],c['key']):SimpleNamespace(**c) for c in raw}
assert len(cities)==len(raw)==revision['checks']['matches']
assert set(cities)=={(d,k) for d in plan['dates'] for k in source[d+'-1']}
for (d,k), c in cities.items():
    assert [c.cash,c.market+c.house]==source[d+'-1'][k]
    assert c.free+c.occupied<=c.population and c.estate==0

grid = set()
for n in plan['levies']:
    grid.update([(100,n,0,0,0,0),(n,100,0,0,0,0)])
    grid.update((n,n,z,600,0,0) for z in plan['serviceCaps'])
grid.update((100,100,z,w,0,0) for z in plan['serviceCaps'] for w in plan['orders'])
grid.update((100,100,0,0,n,0) for n in plan['hidden'])
grid.update((100,100,0,0,0,n) for n in plan['clothOffered'])
seen = defaultdict(set)
aggregates = defaultdict(Counter)
for key, r in cases('cases'):
    c = cities[key]
    policy = tuple(r.pop(k) for k in ('land','household','cap','request','hidden','cloth'))
    assert policy not in seen[key]
    seen[key].add(policy)
    land, household, cap, request, hidden, cloth = policy
    pct = 100-hidden
    occupied = min(c.home,c.grain)
    left = c.grain-occupied
    rent_due = c.area * land * pct // 10000
    rent = min(c.room,rent_due,left)
    old = min(c.grain,c.room)
    total = c.house*household*pct//10000
    silk = min(c.silkRoom,cloth,total//c.silk)
    cash = total+c.market-silk*c.silk
    jobs = min(request,c.free)
    labor = min(jobs,c.population*cap*pct//10000)
    hire = min(jobs-labor,50*(max(0,c.cash-c.wages)//3))
    expense = 3*up(hire,50)
    assert r==dict(family=occupied, entitled=rent_due, rent=rent, estateIn=0, kept=left-rent,
                   oldNet=old-c.home-c.army, net=rent+occupied-c.home-c.army,
                   due=total,silk=silk,cash=cash,service=labor,hired=hire,
                   expense=expense,gap=request-hire-labor,balance=cash-c.wages-expense)
    if policy == (100,100,0,0,0,0):
        for k in (c.date,c.date+'/'+c.owner):
            aggregates[k].update(cities=1,oldGold=c.house+c.market,gold=cash,oldIn=old,newIn=rent,
                                 oldDeficit=int(r['oldNet']<0),deficit=int(r['net']<0),kept=r['kept'])
assert all(seen[k]==grid for k in cities)
assert sum(map(len,seen.values()))==report['checks']
assert {k:dict(v) for k,v in aggregates.items()}==report['totals']|report['owners']
assert sorted(report['ownerAlerts'])==sorted(k for k,v in report['owners'].items()
        if (v['oldIn']-v['newIn'])*100>plan['review']['factionPct']*v['oldIn'])
assert set(report['worldAlerts'])==set(plan['dates'])
assert all(v['gold']==v['oldGold'] and v['deficit']>v['oldDeficit'] for v in report['totals'].values())
print('A',len(cities),'cities',len(grid),'policies',report['checks'],'records. All fields and totals matched.')

grid = {(l,h,r) for l in plan['levies'] for h in plan['hidden'] for r in revision['reserveHistory']}
seen.clear()
aggregates.clear()
for key, r in cases('revision'):
    c = cities[key]
    policy = tuple(r.pop(k) for k in ('land','hidden','history'))
    assert policy not in seen[key]
    seen[key].add(policy)
    land, hidden, history = policy
    old = min(c.grain,c.room)
    due = max(0,min(c.area,old-c.home))
    hidden_grain = up(due*hidden,100)
    listed = due-hidden_grain
    prior = up(listed,4)*history
    cut = up(listed*max(0,100-land),100)
    ask = listed*max(0,land-100)//100
    collected = old-hidden_grain-cut
    borrow = min(ask,prior//2,c.room-collected)
    new = collected+borrow
    assert r==dict(quota=due,listed=listed,outside=hidden_grain,previous=prior,rebate=cut,
                   requested=ask,loan=borrow,incoming=new,reserve=prior+cut-borrow,
                   flow=new-c.home-c.army)
    assert new+r['reserve']+hidden_grain==old+prior and 0<=new<=c.room
    if land==100 and not hidden:
        assert old==new
    aggregates[f'{c.date}/{land}/{hidden}/{history}'].update(n=1,oldIn=old,incoming=new,
        outside=hidden_grain,rebate=cut,loan=borrow,deficit=int(r['flow']<0),oldDeficit=int(old<c.home+c.army))
assert all(seen[k]==grid for k in cities) and sum(map(len,seen.values()))==comparison['cases']
assert {k:dict(v) for k,v in aggregates.items()}==comparison['runs']
print('B',len(cities),'cities',len(grid),'policies',comparison['cases'],'records. All fields and totals matched.')
print('No missing records or duplicated pairs. Neutral B matched every opening.')

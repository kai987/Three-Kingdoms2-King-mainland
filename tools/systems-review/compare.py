"""Check whether each audited rule is also present in the published source.
Exact text anchors only. This does not run the published game."""
from pathlib import Path
from collections import Counter
import csv
import json
import subprocess
import sys

plan = json.loads(Path('docs/verification/systems-review/plan.json').read_text())
base, dev = plan['pages'], plan['review']
anchors = {
    'source/remake/friendly_trade.py': ['buyer.grain += amount'],
    'source/remake/merchandise.py': ['(c.grain-1500)//100', '(100000000-city.grain)//100',
        "if r['from']==e.source else -1", "f['mission']=='patrol' and not f['remaining']",
        "cattle_freight._credit(state,r['buyer'],r['target'],cash)", 'seller.gold -= freight_grant'],
    'source/remake/shipyards.py': ["if city.grain<cost:", "city.grain//4", "require(type(key) is int"],
    'source/remake/strategy_districts.py': ["type(row['leader']) is int"],
    'source/remake/households.py': ["owner = row['owner']"],
    'source/remake/food_trade.py': ["for dest,other in state.cities.items():"],
    'source/remake/city_revenue.py': ['def fund_shortfall('],
    'game/strategy.js': ['host.innerHTML=', '出售限有需求的鄰城', 'filter(Number.isInteger)',
                         'front.inbound', 'a.legs.length>1?1:0'],
    'game/map-grain.js': ['catalog.logistics?.convoys'],
    'game/app.js': ['id="farm-mode"', 'city-information-regional-market'],
    'game/domestic.js': ['personFields.includes(key)?100'],
    'source/remake/logistics.py': ["'max_officers' else 0, 100"],
    'tests/test_remake_delegation_ui.cjs': ['payload.policy.max_officers,99']
}
def lines(commit,path):
    source = subprocess.run(['git','show',commit+':'+path],capture_output=True)
    if source.returncode and not any(m in source.stderr for m in (b'does not exist', b'exists on disk, but not in')):
        raise RuntimeError(source.stderr)
    return source.stdout.decode().splitlines() if source.returncode == 0 else None

def locate(data,q):
    if data is None:
        return 'no file'
    return [n for n,x in enumerate(data,1) if q in x]

src = []
for path,terms in anchors.items():
    a,b = lines(base,path),lines(dev,path)
    for term in terms:
        assert locate(b,term), term
        src.append(dict(file=path,contains=term,pages=locate(a,term),review=locate(b,term)))

root = Path(sys.argv[1])
cases = list(csv.DictReader((root/'cases.csv').open()))
assert len(cases)==len(set((r['seed'],r['scenario']) for r in cases))==90
assert all(int(r['pairs'])==181 for r in cases)
def distribution(field):
    def delta(r):
        return float(r[field+'After'])-float(r[field+'Before'])
    r=max(cases,key=delta)
    return dict(worse=sum(delta(c)>0 for c in cases),better=sum(delta(c)<0 for c in cases),
                worst=dict(seed=r['seed'],scenario=r['scenario'],before=r[field+'Before'],after=r[field+'After']))
result=dict(anchors=src,cases=len(cases),seeds=sorted(set(r['seed'] for r in cases)),
            flags=Counter(f for r in cases for f in r['flags'].split('|')),
            changes={f:distribution(f) for f in ('arrears','winter','lost')})
print(json.dumps(result,indent=1,ensure_ascii=False))

"""Inspect remaining damage without changing a decision or skipping a turn."""
from hashlib import sha256
from collections import Counter
import json
from observe import CampaignSession, OPTIONS, Path, OUT
from remake import granary_safety, industry, workforce

case = '234-02'
ss = CampaignSession([Path('game/data/campaigns')/(case+'.json')], record_journal=False)
ss.command('new', OPTIONS | dict(seed=18402, public_granary_version=2), 0)
for _ in range(36):
    ss.command('observe_turn', {}, ss.revision)
digest = sha256(json.dumps(ss.export_save(compact=True), sort_keys=True).encode()).hexdigest()
assert digest == json.loads((OUT/'cycle.json').read_text())[1]['save']
state=ss.game.state
p=industry.pool(state)
batch=workforce.index(state,p)
data=[]
for k,c in sorted(state.cities.items()):
    row=granary_safety.service(state,k,batch)
    if row['durability'] == 100:
        continue
    data.append(dict(city=k, owner=c.owner, hp=row['durability'], people=len(c.roster.officer_ids),
                     timber=industry.stock(p['towns'][k],'timber'), tools=industry.stock(p['towns'][k],'tools'),
                     free=row.get('free'), gold=c.gold, grade=row['fort']))
result=dict(save=digest,cities=len(state.cities),damage=data)
(OUT/'condition.json').write_text(json.dumps(result,indent=2)+'\n')
print(result['cities'],len(data),Counter(r['hp']//10 for r in data))
print(Counter((bool(r['people']),bool(r['timber'] or r['tools'])) for r in data))

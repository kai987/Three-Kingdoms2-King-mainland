"""Write reproducible aggregates and per-opening observations, no mutable source saves."""
from collections import Counter
from pathlib import Path
from hashlib import sha256
import json

from remake import civil_staff as staff, households as h
from remake.campaign import Campaign, Catalog

plan = json.loads(Path('docs/verification/family-ages/plan.json').read_text())
def write(**fields):
    print(json.dumps(fields, ensure_ascii=False, sort_keys=True, separators=(',',':')), flush=True)

for scenario in plan['scenarios']:
    catalog = Catalog(f'game/data/campaigns/{scenario}.json')
    for seed in plan['seeds']:
        game = Campaign(catalog)
        game.command('new', dict(seed=seed, faction=plan['faction'], households=True), 0)
        state = game.state
        saved = game.export_save()
        view = game.view()
        ages = {k:p['age'] for k,p in view['game']['officers'].items()}
        offers = [r['candidate'] for r in view['catalog']['civil_staff']['cities'].values() if r['candidate']]
        candidates = h.view(game,state)['candidates']
        birth = {str(k):game.person_definition(state,k).birth_year for k in state.officers}
        mismatch = [k for k,v in ages.items() if v != (state.year-birth[k] if birth[k] and state.year >= birth[k] else None)]
        illegal = [p['key'] for p in candidates if p['age'] < (13 if p['female'] else 15)
                   or p['age'] != ages[str(p['key'])]]
        write(scenario=scenario,seed=seed,count=len(ages),mismatch=mismatch,missing=list(ages.values()).count(None),
              candidates=len(candidates), illegal=illegal, offers=[p['age'] for p in offers],
              unchanged=(saved == game.export_save()))
n = plan['samples']
ages, years, gap = Counter(), Counter(), Counter()
digest = sha256()
for i in range(1,n+1):
    record = staff._immutable_record(game, state, i)
    record.update(life_version=2, offered_month=staff.month_index(state))
    d = staff.definition(record)
    age = staff.age_at(record,record['offered_month'])
    lifetime = d.death_year - d.birth_year
    target = 13+i%63
    woman = i%2==1
    other = h._match_age(i, target, woman)
    ages[age] += 1
    years[lifetime] += 1
    gap[abs(target-other)] += 1
    assert other >= (13 if woman else 15) and age == state.year-d.birth_year
    digest.update(bytes([age,lifetime,target,other]))
write(sample=n,ages=ages,lifetimes=years,gap=gap,sequence_sha256=digest.hexdigest())
sizes = Counter(h.birth_count(i,439,'clerk-000003',2622)
                for i in range(1,plan['criteria']['multiple_samples']+1))
write(deliveries=sizes)

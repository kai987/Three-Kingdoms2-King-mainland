"""Independently extract controls from the archived engine, then verify three-source forecasts."""
from pathlib import Path
import json
import sys

from remake.session import CampaignSession
from remake import city_economy

plan=json.loads(Path('docs/verification/food-stages/plan.json').read_text())
rules=json.loads(Path(plan['rules']).read_text())
reference=Path('build/food-stages/openings.json')
control=sys.argv[1:] == ['control']
base={} if control else json.loads(reference.read_text())
files=sorted(Path('game/data/campaigns').glob('[0-9]*.json'))+[Path('game/data/supplements/279-11.json')]
assert len(files)==plan['checks']['openingPairs']
columns='scenario world owned normal'
if not control:
    columns+=' grain meat fish error unpaired'
print(columns.replace(' ','\t'))
for f in files:
    ss=CampaignSession([f],record_journal=False)
    for full in (False,True):
        key=f.stem+'-'+str(int(full))
        options=dict(rules,**plan['options'])
        options.update(full_world=full,disaster_rules_version=20 if full else 19)
        if not control:
            options['food']=3
        v=ss.command('new',options,ss.revision)
        g=ss.game
        s=g.state
        owned={k for k,c in s.cities.items() if c.owner!='neutral'}
        if control:
            record=base[key]={}
            for k in sorted(owned):
                income=city_economy._normal_income(g,k,s,(s.year,s.month),None)
                record[k]=[city_economy._credit_harvest(income,100,None),s.cities[k].grain]
            print(f.stem,int(full),len(owned),sum(r[0] for r in record.values()),sep='\t',flush=True)
            continue
        foods=v['catalog']['city_food']
        record=base[key]
        missing=(owned^foods.keys())|(owned^record.keys())
        assert not missing,(key,missing)
        err=0
        grain=meat=fish=0
        for k in sorted(owned):
            expected,old=record[k]
            r=foods[k]
            a,b,c,d,e=r['normal']
            grain+=a
            meat+=b+c
            fish+=d+e
            err+=abs(expected-sum(r['normal']))
            assert min(r['normal']+r['output'])>=0 and s.cities[k].grain==old
            assert not any(r['held'])
            assert r['net']==sum(r['output'])-r['retained']-r['need']
            job=v['catalog']['city_labor'][k]
            assert job['other']+job['free']+sum(job['jobs'].values())==job['population']
        print(f.stem,int(full),len(owned),sum(r[0] for r in record.values()),grain,meat,fish,err,len(missing),sep='\t',flush=True)
        assert err==0
if control:
    reference.write_text(json.dumps(base,sort_keys=True)+'\n')

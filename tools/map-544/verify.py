"""Compare live GIS profile assignments, Python and native. Emit input vectors for the Worker."""
from collections import Counter
from math import ceil
import json
from remake import survey_march as sm, world_campaign, route_network, march_core, route_hazards as hazard
from remake.campaign import Catalog
from compile import measure, charts, gis, ROOT, rimroads
from remake.travel import kilometers

out = ROOT/'docs/verification/map-544'
temp = ROOT/'build/route-art'
src = ROOT/'game/data/campaigns'
stats=Counter()
seen=set()
rows = ['date\tmeasured\tland\twater\televated\tdeferred']
openings=[src.parent/path for folder in ('campaigns','supplements')
          for path in json.loads((src.parent/folder/'index.json').read_text())['catalogs']]
for path in openings:
    base=Catalog(path)
    base=world_campaign.expand(base,world_campaign.additions(base.data))
    cat=sm.apply(base)
    data=cat.data
    day=str(data['start_year']*100+data['start_month'])
    e=gis['dates'][day]
    live=set(e['sites'])|{p for pair in rimroads for p in pair}
    legs={r['id']:r for r in [*route_network.variants(data['travel_routes']),*data['exploration_routes']]}
    assert set(legs)==set(sm.BASE),day
    tally=Counter()
    for key,r in legs.items():
        p=measure(r,day)
        if p is None:
            assert r['from'] not in live or r['to'] not in live or live.intersection(r.get('via',[])),(day,key)
            tally['deferred']+=1
            continue
        assert p==tuple(sm.DATED.get(day,{}).get(key,sm.BASE[key])),(key,day)
        dry,water=p
        assert abs(sum(s[0]for s in dry)+sum(s[1]for s in water)-r['distance_km'])<.31,(key,day)
        assert r['distance_km']>0 and r['days']>0 and r['altitude_km']>=0
        if not water:
            assert r['days']==max(1,ceil((r['land_km']+r['altitude_km'])/data['travel_rules']['speeds'][r['terrain']]))+r['bridge_days']
        tally['water' if water else 'land']+=1
        if r['altitude_km']>0:tally['elevated']+=1
        seen.add(key)
    rows.append('\t'.join(map(str,[day,len(legs)-tally['deferred'],tally['land'],tally['water'],tally['elevated'],tally['deferred']])))
    stats.update(tally)
print('openings',len(rows)-1,'profiles',len(seen),stats,flush=True)
assert len(rows)==31 and seen==set(sm.BASE)
(out/'epochs.tsv').write_text('\n'.join(rows)+'\n')
# Every permitted direction, incl. one-way bans, across three wind regimes.
base=Catalog(src/'208-10.json')
base=world_campaign.expand(base,world_campaign.additions(base.data))
data=sm.apply(base).data
inputs={k:data[k]for k in ('travel_rules','city_coordinates','travel_hazards')}
count=0
with (temp/'vectors.jsonl').open('w') as stream:
    print(json.dumps(inputs,ensure_ascii=False),file=stream)
    for r in [*route_network.variants(data['travel_routes']),*data['exploration_routes']]:
        for a,b in ((r['from'],r['to']),(r['to'],r['from'])):
            if not hazard._python_route_allowed(data,r,a,b):continue
            for month in (4,7,10):
                with march_core.using_backend('python'):py=hazard.evaluate_leg(data,r,a,b,month)
                with march_core.using_backend('rust'):rust=hazard.evaluate_leg(data,r,a,b,month)
                assert py==rust,(r['id'],month,a,b,{k:(v,rust.get(k))for k,v in py.items()if rust.get(k)!=v})
                assert py['days']>0
                print(json.dumps([r,a,b,month,py],separators=(',',':'),ensure_ascii=False),file=stream)
                count+=1
print('native and reference',count)

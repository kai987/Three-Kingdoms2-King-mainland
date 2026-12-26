"""Remeasure the edited charts. Compare equivalent openings, including transit variants."""
import gc
import json
from pathlib import Path
import sys
from remake import route_network, route_hazards, survey_march
from remake.session import CampaignSession
sys.path.insert(0,'tools/map-544')
from compile import measure, charts

root=Path('game/data')
ids=['san14-candidate-'+x for x in ['0081','0306','0954']]
def opening(file):
    session=CampaignSession([root/file],record_journal=False)
    base=session.world_catalog(session.game.catalog)
    old=survey_march.apply(base,previous=True).data
    new=session.surveyed_catalog(base).data
    date=str(new['start_year']*100+new['start_month'])
    assert date in charts
    assert old['initial_owners']==new['initial_owners']
    groups=','.join(f['name'] for f in base.factions.values() if '匈奴' in f['name'])
    names={p['person_id']:p['name'] for p in new['people']}
    extra=','.join(n for n in names.values() if n in ('羌渠','去卑'))
    placements={}
    for k,typ in [('initial_officers','officer'),('initial_free_officers','free')]:
        for p in new[k]:
            city=p['city']
            placements[p['person_id']]=typ+'/'+city+('/'+str(new['initial_owners'].get(city)) if typ=='officer' else '')
    def status(i):
        assert i in names
        return placements.get(i,new['era_assignments'].get(i,{}).get('year_state','unmatched'))
    def index(data):
        return {r['id']:r for r in route_network.variants(data['travel_routes']+data.get('exploration_routes',[]))}
    a,b=index(old),index(new)
    assert a.keys()==b.keys()
    arrows=[k for k,r in b.items() if r.get('one_way') and r['mode'] in ('sea','river')]
    assert arrows==['jincheng:shuofang:river'],arrows
    key=survey_march.PEARL
    unmatched=[]
    for k,v in survey_march.GUANGXIN.items():
        observed=measure(b[k],date) if k in b else None
        if observed is None:
            unmatched.append(k)
        else:
            assert observed==v,(date,k,observed,v)
    assert key not in unmatched
    for k,r in b.items():
        if k==key:continue
        if a[k]!=r:
            assert k in survey_march.GUANGXIN
            for prop in ['days','bridge_days','distance_km','altitude_km','transfer_days']:
                assert a[k][prop]==r[prop],(k,prop)
    def quote(data,leg):
        return [leg['river_km'],leg['distance_km'],*[route_hazards.evaluate_leg(data,leg,start,end,3)['days']
                        for start,end in [('cangwu','nanhai'),('nanhai','cangwu')]]]
    print(date,groups or '-',extra or '-',*map(status,ids),len(b),arrows[0],*quote(old,a[key]),*quote(new,b[key]),
          ','.join(unmatched) or '-',sep='\t',flush=True)
    return date

print('date','faction','other','0081','0306','0954','routes','one_way','river_before','total_before',
      'down_before','up_before','river_now','total_now','down_now','up_now','unavailable',sep='\t')
dates=[]
for folder in ['campaigns','supplements']:
    for file in json.loads((root/folder/'index.json').read_text())['catalogs']:
        dates.append(opening(file))
        gc.collect()
assert len(set(dates))==30

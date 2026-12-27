"""Read both playable maps, then compare every full-world route including variants."""
from pathlib import Path
import sys
from remake import route_network, route_hazards, survey_march
from remake.session import CampaignSession
sys.path.insert(0,'tools/map-544')
from compile import measure, charts

root=Path('game/data')
files=sorted((root/'campaigns').glob('[0-9]*.json')) + [root/'supplements/279-11.json']
assert len(files)==len(charts)==30
for world in (False,True):
    session=CampaignSession([files[0]],record_journal=False)
    session.command('new',dict(full_world=world,faction='han',seed=18402),0)
    game=session.game.state
    view=session.view()['catalog']
    cities={c['id']:view['map_names'].get(c['id'],c['name']) for c in view['cities']
            if c['id'] in game.cities and game.cities[c['id']].owner=='han'}
    direct={'wei','jingzhao','henan','chenliu','yan','shuofang','wuyuan','yunzhong',
            'donglai','langya','taishan','xuantu','liang','pengcheng','youbeiping'}
    assert set(cities)==direct.union({'xiyu'} if world else set())
    assert cities['yan']=='廣陽'
    print('18402',world,cities)

def legs(data):
    return {r['id']:r for r in [*route_network.variants(data['travel_routes']),*data['exploration_routes']]}

def days(data,r):
    return [route_hazards.evaluate_leg(data,r,start,end,3)['days']
            for start,end in (('taxila','mathura'),('mathura','taxila'))]

print('opening routes distance old_tolls new_tolls old_days new_days   March_old March_new')
for file in files:
    s=CampaignSession([file],record_journal=False)
    base=s.world_catalog(s.game.catalog)
    old=s.surveyed_catalog(base,prior_punjab=True).data
    new=s.surveyed_catalog(base).data
    date=str(new['start_year']*100+new['start_month'])
    assert charts[date][1]['taxila','mathura']==survey_march.PUNJAB_ACCESS[0]
    a,b=legs(old),legs(new)
    key=survey_march.PUNJAB
    assert a.keys()==b.keys()
    assert {k for k in a if a[k]!=b[k]}=={key}
    u,v=a[key],b[key]
    assert measure(v,date)==(survey_march.PUNJAB_ACCESS,[])
    assert u['distance_km']==v['distance_km']==902.3
    assert v['bridge_days']==5 and v['days']==u['days']+3
    assert all(j==i+3 for i,j in zip(days(old,u),days(new,v)))
    print(date,len(a),v['distance_km'],u['bridge_days'],v['bridge_days'],u['days'],v['days'],days(old,u),days(new,v),flush=True)

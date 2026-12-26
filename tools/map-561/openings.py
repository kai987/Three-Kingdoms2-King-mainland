"""Pair the 30 published openings against their immutable V8 save graphs."""
from collections import Counter
from pathlib import Path
import gc
import json

from remake import survey_march, world_campaign as world
from remake.session import CampaignSession, faction_resources, faction_officer_counts

root=Path('game/data')
out=Path('build/m561')
expected={}
print('date','scenario','station','owner','court','towns','factions','staff','army','km','days','other_changes',sep='\t')

def totals(row):
    result=Counter()
    for values in row.values():
        result.update(values)
    return result

def compare(file):
    s=CampaignSession([root/file],record_journal=False)
    base=s.game.catalog
    old=survey_march.apply(world.expand(base,s._world_pack,legacy=8))
    new=s.surveyed_catalog(s.world_catalog(base))
    a,b=old.data,new.data
    date=b['start_year']*100+b['start_month']
    owner='han' if date<=18806 else 'realm_xiyu' if date<22202 else 'wei'
    seat='柳中城' if date<22202 else '海頭城'
    assert b['initial_owners']==dict(a['initial_owners'],xiyu=owner)
    assert b['city_coordinates']==dict(a['city_coordinates'],xiyu=b['city_coordinates']['xiyu'])
    assert seat in b['city_history']['xiyu']['detail']
    assert a['active_cities']==b['active_cities'] and len(a['people'])==len(b['people'])
    assert set(new.factions)==set(old.factions)-({'realm_xiyu'} if owner!='realm_xiyu' else set())
    assert all(b['initial_owners'][k]=='realm_'+k for k in ('qiuci','yutian','shanshan'))
    assert all(new.map_cities[k]==v for k,v in old.map_cities.items() if k!='xiyu')
    assert totals(faction_resources(old))==totals(faction_resources(new)),(date,
        totals(faction_resources(old)),totals(faction_resources(new)))
    routes={}
    for r,t in zip(a['travel_routes'],b['travel_routes'],strict=True):
        assert r['id']==t['id']
        if 'xiyu' in (t['from'],t['to']):
            routes[t['id']]=[t['distance_km'],t['days']]
        else:
            assert r==t,t['id']
    assert len(routes)==4
    court=new.factions[owner]['name']
    view=s.command('new',dict(faction='observer',full_world=True,seed=561),0)['catalog']
    assert s.game.state.cities['xiyu'].owner==owner
    assert s.game.catalog is new
    assert len(s.game.state.cities['xiyu'].roster.officer_ids)==2
    resource=faction_resources(new)[owner]
    count=faction_officer_counts(new)[owner]
    assert view['faction_resources'][owner]==resource,(date,resource,view['faction_resources'][owner])
    assert view['faction_officers'][owner]==count
    expected[str(date)]=dict(id=b['id'],seat=seat,owner=owner,court=court,resources=resource,
                             count=count,routes=routes,position=new.map_cities['xiyu']['position'])
    print(date,b['id'],seat,owner,court,len(b['active_cities']),len(new.factions),count,
          resource['troops'],*(','.join(str(v[i]) for v in routes.values()) for i in range(2)),0,sep='\t',flush=True)

for folder in ['campaigns','supplements']:
    for f in json.loads((root/folder/'index.json').read_text())['catalogs']:
        compare(f)
        gc.collect()
assert len(expected)==30
(out/'expected.json').write_text(json.dumps(expected,ensure_ascii=False,indent=2)+'\n')

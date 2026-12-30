"""Compare each playable opening with the corresponding V9 surveyed save."""
import gc
import json
from pathlib import Path

from remake import india, survey_march, world_campaign as world
from remake.session import CampaignSession, faction_resources, faction_officer_counts

root = Path('game/data')
expected = {}
print('date','scenario','towns','forces','victory','paithan','old_changes','roads',sep='\t')


def compare(file):
    s = CampaignSession([root/file],record_journal=False)
    base = s.game.catalog
    old = survey_march.apply(world.expand(base,s._world_pack,legacy=9))
    new = s.surveyed_catalog(s.world_catalog(base))
    a,b = old.data,new.data
    year = b['start_year']
    date = year*100+b['start_month']
    owners = {k:'realm_'+k for k in india.SITES}
    if year<225:
        owners['vijayapuri']='realm_paithan'
    assert b['initial_owners']=={**a['initial_owners'],**owners}
    assert len(a['people'])+6==len(b['people'])
    assert set(new.factions)==set(old.factions)|set(owners.values())
    assert all(b['city_coordinates'][k]==p for k,p in a['city_coordinates'].items())
    assert all(new.map_cities[k]==v for k,v in old.map_cities.items())
    assert not any('pallava' in k for k in new.factions)
    assert b['initial_owners']['balkh']==('realm_balkh' if year>=249 else 'realm_taxila')
    assert {r['id']:r for r in a['travel_routes']}=={
        r['id']:r for r in b['travel_routes'] if r['id'] not in india.MEASURED}
    routes={r['id']:[r['distance_km'],r['days'],r['bridge_days'],r['peak_m']]
            for r in b['travel_routes'] if r['id'] in india.MEASURED}
    assert len(routes)==4
    s.command('new',dict(faction='observer',full_world=True,seed=563),0)
    assert s.game.catalog is new
    for key,owner in owners.items():
        city=s.game.state.cities[key]
        assert city.owner==owner and len(city.roster.officer_ids)==2
    title=new.factions['realm_paithan']['name']
    assert title==('百乘' if year<225 else '派坦地方勢力')
    resources=faction_resources(new)
    counts=faction_officer_counts(new)
    expected[date]=dict(id=b['id'],owners=owners,routes=routes,
                        forces={o:[new.factions[o]['name'],counts[o],resources[o]] for o in owners.values()})
    print(date,b['id'],len(b['active_cities']),len(new.factions),owners['vijayapuri'],title,0,
          ','.join(routes),sep='\t',flush=True)


for folder in ['campaigns','supplements']:
    for file in json.loads((root/folder/'index.json').read_text())['catalogs']:
        compare(file)
        gc.collect()
assert len(expected)==30
Path('build/m563/expected.json').write_text(json.dumps(expected,ensure_ascii=False,indent=2)+'\n')

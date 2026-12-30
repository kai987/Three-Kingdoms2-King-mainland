"""Compare 30 paired openings. Run with PYTHONPATH=source from repository root."""
from pathlib import Path
import gc
import json
from remake import diplomacy, diplomacy_openings, world_campaign as world, silk_road
from remake.session import CampaignSession

root = Path('game/data')
seats = set(silk_road.SITES)


def check(path):
    s = CampaignSession([path], record_journal=False)
    base = s.game.catalog
    old = world.expand(base,s._world_pack,legacy=11)
    current = s.world_catalog(base)
    data = current.data
    date = data['start_year']*100 + data['start_month']
    group = data['main_scenario']['group']
    assert set(data['active_cities']) - set(old.data['active_cities']) == seats
    assert len(data['active_cities']) == len(old.data['active_cities'])+5
    for field in ('city_coordinates','initial_owners','initial_city_resources','initial_governors'):
        assert all(data[field][k]==v for k,v in old.data[field].items()), (date,field)
    assert all(current.factions[k]==v for k,v in old.factions.items())
    assert len(current.by_id)==len(old.by_id)+10
    assert all(current.by_id[k]==v for k,v in old.by_id.items())
    old_legs = {r['id']:r for r in old.data['travel_routes']}
    new_legs = {r['id']:r for r in data['travel_routes']}
    assert new_legs.keys()-old_legs.keys()==silk_road.MEASURED.keys()
    assert all(new_legs[r]==v for r,v in old_legs.items())
    for key,(access,_) in silk_road.MEASURED.items():
        road = new_legs[key]
        assert road['distance_km']==round(access[0][0],1) and road['peak_m']==access[0][3]
    current_seats = {k:data['initial_owners'][k] for k in sorted(seats)}
    additions = set(current_seats.values())
    assert additions==current.factions.keys()-old.factions.keys() and len(additions)==5
    assert current_seats['merv']==('realm_arsacid' if date<22401 else 'realm_sasan')
    pack = s._world_pack
    preview = next((pack[t] for t in ('late','middle','transition') if data['start_year']>=pack[t+'_year']),pack)
    player = current_seats[sorted(seats)[len(dates)%5]]
    view = s.command('new',dict(faction=player,full_world=True,seed=2026),0)
    t = s.game.state
    for site,owner in current_seats.items():
        assert t.cities[site].owner==preview['initial_owners'][site]==owner
        assert view['catalog']['faction_resources'][owner]==preview['faction_resources'][owner]
        assert len(t.cities[site].roster.officer_ids)==2
        faction=current.factions[owner]
        assert faction in preview['factions'] and faction['city']==site
        chief = current.by_id[data['faction_rulers'][owner]]
        assert chief['name']==faction['captain'] and chief['person_id']==data['initial_governors'][site]['person_id']
    present={c.owner for c in t.cities.values()}-{'neutral'}
    rated={}
    for a,b,value in diplomacy_openings.frontier(date,True,group!='if'):
        if a in present and b in present and {a,b}&additions:
            key=diplomacy._pair(a,b)
            assert key not in rated
            rated[key]=value
    pairs=set()
    for a in additions:
        for b in present-{a}:
            key=diplomacy._pair(a,b)
            pairs.add(key)
            assert key not in t.extension['diplomacy']['treaties']
            assert diplomacy.relation(t,a,b)==diplomacy.relation(t,b,a)==rated.get(key,50),(date,key)
    save = s.export_save(compact=True)
    s.load_save(save,s.revision)
    assert save==s.export_save(compact=True)
    print(date,group,len(t.cities),player,current_seats['merv'],len(pairs),len(pairs)-len(rated),
          json.dumps(rated,sort_keys=True,separators=(',',':')),sep='\t',flush=True)
    return date


# Literal observer save exported from the baseline, not rebuilt by v12.
previous=json.loads(Path('docs/verification/map-566/v11-opening.json').read_text())
session=CampaignSession([root/'campaigns/184-02.json'], record_journal=False)
session.load_save(previous,session.revision)
assert len(session.game.state.cities)==202 and session.export_save(compact=True)==previous
del session, previous
dates=[]
print('opening','group','cities','player','merv','pairs','neutral','ratings',sep='\t')
for group in ('campaigns','supplements'):
    for filename in json.loads((root/group/'index.json').read_text())['catalogs']:
        dates.append(check(root/filename))
        gc.collect()
assert len(set(dates))==30

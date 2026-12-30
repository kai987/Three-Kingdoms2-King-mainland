"""Compare v10 against the new openings with the same seed and compiled rules."""
import gc
import json
from pathlib import Path
from remake import diplomacy, diplomacy_openings, world_campaign
from remake.session import CampaignSession, faction_resources
from remake.southern_xiongnu import FACTION, QIANGQU, QUBEI, YUFULUO, HUCHUQUAN

root = Path('game/data')


def check(path):
    session = CampaignSession([path], record_journal=False)
    base = session.game.catalog
    old = world_campaign.expand(base, session._world_pack, legacy=10)
    scenario = session.view()['catalog']['scenarios'][0]
    plan = scenario.get('steppe')
    current = session.world_catalog(base)
    data = current.data
    assert old.data['city_coordinates'] == data['city_coordinates']
    assert old.data['travel_routes'] == data['travel_routes']
    assert old.opening_garrisons[0] == current.opening_garrisons[0]
    before, after = old.opening_garrisons[1], current.opening_garrisons[1]
    assert all(after[p] == value for p,value in before.items())
    date = data['start_year']*100 + data['start_month']
    historical = data['main_scenario']['group'] != 'if'
    independent = historical and date < 21607
    delta = [k for k,owner in old.data['initial_owners'].items() if data['initial_owners'][k] != owner]
    assert independent == (FACTION in current.factions) == bool(plan and plan['faction'])
    assert len(delta) == int(independent)
    person_ids = [r['person_id'] for k in ['initial_officers','initial_free_officers'] for r in data[k]]
    assert len(person_ids) == len(set(person_ids))
    leader = '-'
    if independent:
        seat, = delta
        assert old.data['initial_owners'][seat] == 'neutral'
        assert current.factions[FACTION] == plan['faction']
        assert faction_resources(current)[FACTION] == plan['stocks']
        ruler = current.by_id[data['faction_rulers'][FACTION]]
        assert ruler['person_id'] == (QIANGQU if date<18803 else YUFULUO if date<19501 else HUCHUQUAN)
        leader = ruler['name']
        assert QUBEI in person_ids
    result = session.command('new', dict(faction=FACTION if independent else 'observer',full_world=True,seed=2026),0)
    state = session.game.state
    if independent:
        assert result['catalog']['faction_resources'][FACTION] == plan['stocks']
    active = {c.owner for c in state.cities.values()} - {'neutral'}
    contacts = {}
    for a,b,score in diplomacy_openings.frontier(date,True,historical):
        if a not in active or b not in active:
            continue
        key = diplomacy._pair(a,b)
        assert a!=b and key not in contacts
        contacts[key] = diplomacy.relation(state,a,b)
        assert contacts[key]==score,(date,key,contacts[key],score)
    save = session.export_save(compact=True)
    session.load_save(save,session.revision)
    assert save == session.export_save(compact=True)
    print(date,data['main_scenario']['group'],len(data['active_cities']),leader,','.join(delta) or '-',
          len(data.get('steppe_posts',())),len(contacts),json.dumps(contacts,sort_keys=True,separators=(',',':')),
          sep='\t',flush=True)
    return date


dates = []
print('opening','group','cities','leader','camp','posts','contacts','ratings',sep='\t')
for folder in ('campaigns','supplements'):
    for filename in json.loads((root/folder/'index.json').read_text())['catalogs']:
        dates.append(check(root/filename))
        gc.collect()
assert len(set(dates)) == 30

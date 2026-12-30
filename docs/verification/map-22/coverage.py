"""Check opening garrisons and directional exposure independently of the map."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'source'))
from remake.campaign import Campaign, Catalog
from remake import historical_campaigns, military_map, route_hazards

seed = 2026
for file in json.loads((ROOT/'game/data/campaigns/index.json').read_bytes())['catalogs']:
    path = ROOT/'game/data'/file
    game = Campaign(Catalog(path), record_journal=False)
    game.command('new', dict(faction='observer', seed=seed), game.revision)
    state = game.state
    save = game.export_save(compact=True)
    report = military_map.snapshot(game, state, game.revision)
    assert game.export_save(compact=True) == save
    assert report['cities'].keys() == state.cities.keys()
    assert not report['columns'] and not report['curves']
    incoming = {key: set() for key in state.cities}
    for link in game._known_routes(state):
        for a,b in [(link['from'],link['to']), (link['to'],link['from'])]:
            if a not in state.cities or b not in state.cities:
                continue
            first, second = state.cities[a].owner, state.cities[b].owner
            if first == second or 'neutral' in (first,second) or historical_campaigns.allied(state, first, second):
                continue
            if route_hazards._python_route_allowed(game.catalog.data, link, a, b):
                incoming[b].add(a)
    strengths = {}
    for key, city in state.cities.items():
        soldiers = [state.officers[i] for i in city.roster.officer_ids]
        strengths[key] = sum(o.troops for o in soldiers if o.alive and o.faction_id == city.owner)
    for key, city in state.cities.items():
        rivals = sorted(incoming[key], key=lambda a: (-strengths[a], a))
        assert report['cities'][key] == dict(active=strengths[key], reserves=city.reserves, rivals=rivals)
    result = dict(scenario=path.stem, seed=seed, sha256=sha256(path.read_bytes()).hexdigest(),
                  checksum=save['checksum'], cities=len(state.cities), troops=sum(strengths.values()),
                  front=sum(bool(others) for others in incoming.values()),
                  pressure=sum(any(strengths[a]>strengths[b] for a in others) for b,others in incoming.items()),
                  report=sha256(json.dumps(report, sort_keys=True).encode()).hexdigest())
    print(json.dumps(result, sort_keys=True), flush=True)

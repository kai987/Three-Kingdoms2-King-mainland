"""Replay all published calendar openings without simulating player turns."""
from pathlib import Path
import json
from remake.canals import WORKS
from remake.campaign import Catalog
from remake.route_network import available
from remake.estuary_data import PASSAGES, CANALS

out = {}
for file in sorted(Path('game/data/campaigns').glob('[0-9]*.json')):
    c = Catalog(file)
    data = c.data
    date = data['start_year'], data['start_month']
    routes = {r['id']:r for r in data['travel_routes']}
    live = set(data['active_cities'])
    open_canals, absent, future = [], [], []
    for route, via in CANALS:
        r = routes[route['id']]
        work = WORKS.get(r['canal'])
        ready = work is None or date >= work.opens
        assert ready == available(r,*date)
        ends = {r['from'],r['to']}
        (future if not ready else open_canals if ends <= live else absent).append(r['id'])
    for r,refs,via in PASSAGES:
        assert routes[r['id']]['geo']==r['geo']
        assert routes[r['id']]['draw'][0]['points'][0]==c.map_cities[r['from']]['position']
        assert routes[r['id']]['draw'][-1]['points'][-1]==c.map_cities[r['to']]['position']
        assert all(i in c.map_cities for i in via)
    out[file.name] = dict(date=date,cities=len(live),added_sea=len(PASSAGES),
                         eligible=open_canals,missing_terminal=absent,unfinished=future)
assert len(out)==29 and sum(r['cities'] for r in out.values())==4053
print(json.dumps(out,indent=2))

"""Play a seeded southward voyage through the campaign command entry point."""
from hashlib import sha256
import json
from pathlib import Path

from test_remake_southern_mission import SouthernMissionTests, mission

case = SouthernMissionTests()
g = case.begin_mission()
case.reach_offer(g)
case.command(g, mission.COMMAND, action='decline')
for _ in range(140):
    s = g.state
    if (s.year,s.month) >= mission.RETURN_DATE:
        break
    case.next_turn(g)
    if g.state.extension[mission.COMMAND]['visited'] == 2 and s.extension[mission.COMMAND]['visited'] < 2:
        path = Path('build/m222/funan.json')
        path.write_text(json.dumps(g.export_save(compact=True),ensure_ascii=False))
        print(path,sha256(path.read_bytes()).hexdigest())
        g = case.round_trip(g)
else:
    raise AssertionError('missed return')
assert [k for k in case.realm_events(g) if k in mission.STOPS] == list(mission.STOPS)
assert g.state.cities['luzon'].owner == 'neutral'
assert all(g.state.officers[g.catalog.ids[k]].faction_id == 'wu' for k in mission.ENVOYS)
events = g.state.extension['events']
for row in events.get('milestones', []) + events['items']:
    if row['kind'] in mission.EVENTS or (row['kind']=='officer_appeared' and row['person_ids'][0] in mission.ENVOYS):
        print(row['turn'],row['year'],row['month'],row['day'],row['kind'],*row['person_ids'])
case.round_trip(g)

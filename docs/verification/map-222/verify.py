"""Read the unmodified parent in a separate interpreter. Never load a live user's save."""
from hashlib import sha256
import json
from math import dist
from pathlib import Path
import sys
from unittest.mock import patch

from test_remake_southern_mission import Headless, SouthernMissionTests, mission, ROOT
from test_remake_luzon_settlement import HeadlessCampaign, LuzonSettlementTests
from remake.campaign import Catalog, verified_save_content
from remake.historical_chapters import WU_FUNAN
from remake.route_hazards import evaluate_leg

out = Path('build/m222/saves')
parent = Path(sys.argv[2]).resolve()
assert ROOT == (parent if sys.argv[1] == 'old' else Path.cwd())
case = SouthernMissionTests()


def store(game, name):
    for compact in (False, True):
        file = out / f'{name}.{int(compact)}.json'
        file.write_text(json.dumps(game.export_save(compact=compact), ensure_ascii=False))
        print(file.name, sha256(file.read_bytes()).hexdigest())


def archives(game):
    events = game.state.extension['events']
    return [e['kind'] for e in events.get('milestones', []) + events['items']]


if sys.argv[1] == 'old':
    out.mkdir(exist_ok=True, parents=True)
    game = case.start('227-02')
    assert archives(game).count(WU_FUNAN) == 1
    store(game, '227-02.legacy')
    game = case.begin_mission()
    store(game, '238-01.survey')
    case.reach_offer(game)
    store(game, '238-01.offer')
    command = HeadlessCampaign.command

    def capture(self, kind, payload, revision):
        result = command(self, kind, payload, revision)
        if kind == 'depart' and payload['target'] == 'luzon':
            store(self, '200-01.underway')
        return result

    with patch.object(HeadlessCampaign, 'command', capture):
        LuzonSettlementTests().test_seaborne_foundation_and_save_use_the_real_arrival_queue()
    sys.exit(0)


from remake.restore_routes import departure_quote, restore_map_221


def atlas(base):
    return json.loads((base/'game/map-geography.js').read_text().split('=', 1)[1].strip().rstrip(';'))


old, new = atlas(parent), atlas(Path.cwd())
for key in new.keys() - {'paths', 'anchors', 'labels'}:
    assert old[key] == new[key], key
sea, access = '1141 697:1127 923', '1127 923:1152 933'
assert old['paths'].keys() == new['paths'].keys()
assert {key for key in new['paths'] if old['paths'][key] != new['paths'][key]} == {sea, access}


def length(points):
    return sum(map(dist, points, points[1:]))


road = new['paths'][access]
assert new['paths'][sea][-1] == road[0] and road[-1] == new['cities']['luzon']
assert road[0][1] < road[-1][1] and length(road) < length(old['paths'][access])/3
print(len(new['paths']), 'paths, only two changed. Access lengths', length(old['paths'][access]), length(road))

files = sorted(Path('game/data/campaigns').glob('[0-9]*.json'))
assert len(files) == 29
for file in files:
    a, b = json.loads((parent/file).read_bytes()), json.loads(file.read_bytes())
    if file.stem == '238-01':
        def route(data):
            return next(row for row in data['travel_routes'] if row['id'] == 'yizhou:luzon:sea')
        for pair in (('yizhou','luzon'), ('luzon','yizhou')):
            days = []
            for month in range(1, 13):
                previous, current = [evaluate_leg(d, route(d), *pair, month) for d in (a, b)]
                assert departure_quote(current, previous) == previous, (pair, month, previous, current)
                bad = dict(previous, days=previous['days']-1)
                assert departure_quote(current, bad) != bad
                days.append((previous['days'], current['days']))
            print(pair, 'monthly (old, new)', days)
    assert restore_map_221(b) and a == b, file
    raw = (json.dumps(b, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
    assert raw == (parent/file).read_bytes() and 'shangjun' in b['active_cities'], file
print('All 29 parent catalogs reconstructed byte for byte.')

saves = sorted(out.glob('*.json'))
assert len(saves) == 8
for file in saves:
    scenario, kind, compact, _ = file.name.split('.')
    payload = json.loads(file.read_text())
    before = verified_save_content(payload)['state']
    g = Headless(Catalog(Path('game/data/campaigns') / (scenario + '.json')))
    g.load_save(payload, 0)
    assert g.to_dict() == before, file
    g = case.round_trip(g)
    if compact == '1':
        if kind == 'legacy':
            case.next_turn(g)
            assert archives(g).count(WU_FUNAN) == 1
            assert mission.view(g, g.state)['stage'] == 'survey'
            while mission.view(g, g.state)['stage'] == 'survey':
                case.next_turn(g)
            assert case.realm_events(g) == [mission.LANDED]
            assert mission.view(g, g.state)['stage'] == 'offer'
        elif kind == 'survey':
            case.reach_offer(g)
        elif kind == 'offer':
            case.command(g, mission.COMMAND, action='decline')
            assert mission.view(g, g.state)['stage'] == 'declined'
        else:
            assert kind == 'underway'
            turns = g.state.extension['travel']['marches'][0]['quote']['turns']
            for _ in range(turns):
                assert g.state.cities['luzon'].owner == 'neutral'
                case.next_turn(g)
            assert g.state.cities['luzon'].owner == 'wu'
        case.round_trip(g)
    print(file.name, 'OK')

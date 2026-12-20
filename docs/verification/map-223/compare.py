"""Create old fixtures in the parent interpreter, then resume in the candidate."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from test_remake_southern_mission import SouthernMissionTests, Headless, ROOT, mission

out = Path('build/m223')
old = sys.argv[1] == 'old'
assert ROOT == Path(sys.argv[2]).resolve()
test = SouthernMissionTests()
original = ['linyi', 'funan', 'dunxun', 'panpan', 'sidiao', 'yediao', 'pyu', 'shan']
current = ['linyi', 'funan', 'jinlin', 'dunxun', 'panpan', 'langyaxiu', 'sidiao', 'yediao', 'pyu', 'shan']


def save(game, name, compact):
    path = out / (name + '.json')
    path.write_text(json.dumps(game.export_save(compact=compact), ensure_ascii=False))
    print(path.name, sha256(path.read_bytes()).hexdigest())
    return path


def load(catalog, path):
    resumed = Headless(catalog)
    resumed.load_save(json.loads(path.read_text()), 0)
    return resumed


def run():
    game = test.begin_mission()
    test.reach_offer(game)
    test.command(game, mission.COMMAND, action='decline')
    route = original if old else current
    while (game.state.year, game.state.month) < mission.RETURN_DATE:
        n = game.state.extension[mission.COMMAND]['visited']
        test.next_turn(game)
        assert game.state.turn <= 139
        count = game.state.extension[mission.COMMAND]['visited']
        if count != n:
            assert count == n + 1
            site = route[n]
            if old and count in (2, 3, 8):
                for compact in (False, True):
                    save(game, f'previous-{count}-{int(compact)}', compact)
            if not old and site in ('jinlin', 'langyaxiu'):
                path = save(game, site, True)
                game = load(game.catalog, path)
    assert game.state.turn == 139
    events = game.state.extension['events']
    rows = events.get('milestones', []) + events['items']
    dates = {r['kind'][9:]: r['turn'] for r in rows if r['kind'] in mission.STOPS}
    assert list(dates) == route
    assert sum(r['kind'] in mission.STOPS for r in rows) == len(route)
    assert [r['turn'] for r in rows if r['kind']=='officer_appeared' and r['person_ids'][0] in mission.ENVOYS] == [139,139]
    # Compare every city's holdings and the random stream after the same orders.
    state = game.state
    ledger = [(city.id, city.gold, city.grain, city.reserves) for city in state.cities.values()]
    results = dict(dates={k:dates[k] for k in original}, draws=state.rng.draws, ledger=ledger)
    normalized = json.dumps(results, sort_keys=True)
    print('stops', dates, 'return', state.turn, 'city ledger / draws / original dates', sha256(normalized.encode()).hexdigest())
    frozen = out / 'previous-ledger.json'
    if old:
        frozen.write_text(normalized)
    else:
        assert normalized == frozen.read_text()
        for n in (2, 3, 8):
            for compact in (0, 1):
                name = f'previous-{n}-{compact}.json'
                g = load(game.catalog, out / name)
                assert g.state.extension[mission.COMMAND]['visited'] == n
                for _ in range(20):
                    test.next_turn(g)
                    if g.state.extension[mission.COMMAND]['visited'] != n:
                        break
                reached = [kind[9:] for kind in test.realm_events(g) if kind in mission.STOPS]
                assert reached == original[:n+1]
                test.round_trip(g)
                print(name, 'resumed', reached[-1], 'OK')


run()

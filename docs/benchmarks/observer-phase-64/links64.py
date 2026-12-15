"""Check directed links outside AI selection. No mutations or extra commands."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from remake import army_ration_budget as budget, march_core, route_hazards, winter_travel as travel, winter_weather
from remake.campaign import Campaign, Catalog


def check(base):
    parent = Path(__file__).resolve().parents[1]
    inputs = json.loads((parent/'observer-negative-lane-optimization/identity.json').read_bytes())['inputs']
    for t in (736, 721, 181, 1):
        raw = (base/('735.json' if t == 736 else f'inputs/{t-1:03d}.json')).read_bytes()
        assert sha256(raw).hexdigest() == inputs[str(t)]
        save = json.loads(raw)
        catalog = Catalog(Path('game/data/campaigns') / (save['scenario'][8:] + '.json'))
        game = Campaign(catalog, record_journal=False)
        game.load_save(save, 0)
        state = game.state
        before = game.export_save()['checksum']
        counts, proof = Counter(), sha256()
        first = max(1, state.extension[winter_weather.POOL]['tick'])
        assert budget.supported(state)
        for road in sorted(game._known_routes(state), key=lambda r: r['id']):
            a, b = road['from'], road['to']
            for u, v in ((a, b), (b, a)):
                if u not in state.cities or v not in state.cities:
                    continue
                if not route_hazards.route_allowed(catalog.data, road, u, v):
                    continue
                leg = route_hazards.evaluate_leg(catalog.data, road, u, v, state.month)
                quote = game._quote([u, v], [leg])
                parts = travel.plan(game, quote)
                end = quote['days'] * travel.QUANTA
                assert end == sum(p.work for p in parts)
                counts[road['mode']] += 1
                for pos in (0, travel.QUANTA // 3, end - 1):
                    region = catalog.climate.cities[v]['climate_region_id']
                    day = travel.day(state, parts, pos, rest_region=region, stop=end)
                    price = travel.forecast(game, state, quote, position=pos, stop=end)
                    weights = travel.cargo_weights(game, state, quote, pos)
                    counts['positions'] += 1
                    items = []
                    for start in (first, first + 1, first + 13):
                        s = budget.segment(game, state, quote, state.cities[u].owner,
                                           position=pos, first_meal=start)
                        items.append(s)
                        counts['meals'] += 1
                        counts['blocked'] += int(s is None)
                    proof.update((repr((road['id'], u, v, pos, day, price, weights, items)) + '\n').encode())
        assert before == game.export_save()['checksum']
        yield dict(turn=t, input=inputs[str(t)], counts=dict(counts), proof=proof.hexdigest())


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    with march_core.using_backend('python'):
        print(json.dumps(list(check(Path(sys.argv[1]))), indent=2))

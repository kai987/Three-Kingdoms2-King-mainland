"""Compare the exact committed page builders on a seeded synthetic supply ledger."""
from collections import Counter
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from random import Random
from subprocess import check_output
import sys
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT/'source'), str(ROOT/'tests')]
from test_remake_transport_coordination import CoordinationTests
from remake import command_books, grain_dispatch, strategic_granary

BUILDS = json.loads((HERE/'builds.json').read_text())['builds']


def load(arm, name):
    path = 'source/remake/transport_' + name + '.py'
    code = check_output(['git', 'show', BUILDS[arm]['commit'] + ':' + path], cwd=ROOT)
    key = 'remake.check_' + arm + '_' + name
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(key, loader=None))
    sys.modules[key] = module
    exec(compile(code, path, 'exec'), module.__dict__)
    return module


def check():
    seed = 470018
    rng = Random(seed)
    game = CoordinationTests().recovery()
    state = game.state
    state.phase = 'ai'
    arms = []
    for arm in 'AB':
        op = load(arm, 'candidates').Pass(game, state, 'wei', efficient=True)
        op.city_offers = load(arm, 'offer_cache').CityOfferCache()
        arms.append((op, load(arm, 'demands').Demand))
    ids = list(range(49))
    targets = ids[-7:]
    inventory = dict.fromkeys(ids, 0)
    dates = dict.fromkeys(targets, 0)
    totals = Counter()
    digest = sha256()
    books = 4
    reverse, holds = set(), []
    for step in range(1024):
        src, dest = rng.choice(ids), rng.choice(targets)
        event = rng.choice(['idle','idle','order','order','change','deadline','reverse',
                            'books','failed','wider','hold','reorder','clear','subset'])
        totals[event] += 1
        if event == 'change':
            inventory[src] += 1
        if event == 'deadline':
            dates[dest] += 1
        if event == 'reverse':
            reverse.symmetric_difference_update({(src, dest)})
        if event == 'books':
            books = rng.choice([0, 1, 2, 4])
        if event == 'hold':
            holds = [dict(source=src, target=dest, owner='wei', id=step, load=8, rations=2)]
        if event == 'reorder':
            rng.shuffle(ids)
        keys = ids[5:] if event == 'subset' else ids
        plan = SimpleNamespace(budgets={i:inventory[i] for i in keys}, cities=dict.fromkeys(keys, 1))
        page = rng.sample(targets, rng.randint(1, len(targets)))
        results = []
        for op, Demand in arms:
            op.next_plan()
            cache = op.city_offers
            if event in ('order', 'failed', 'wider'):
                row = SimpleNamespace(channel='relief' if event == 'wider' else 'ordinary',
                                      source=src, target=dest)
                cache.after_order(row, event != 'failed')
            if event == 'clear':
                cache.clear()
            demands = [Demand('wei', 'city', target, 1, 20+dates[target], 500, 500) for target in page]
            groups = []
            def price(batch, budget, *, sources):
                groups.append(([d.target for d in batch], sorted(sources)))
                for d in batch:
                    for source in keys:
                        if source not in sources:
                            continue
                        k = (source + d.target + step) % 9
                        if k != 3:
                            blocked = op._reasons(d, source)
                            blocked[str(k)] += 2
                            blocked['common'] += 1
                        if k < 4:
                            yield SimpleNamespace(source=source, target=d.target, price=step)
            op._city_routes = price
            with (patch.object(command_books, 'remaining', return_value=books),
                  patch.object(grain_dispatch, '_reverse_shipments', return_value=reverse),
                  patch.object(strategic_granary, 'commitments', return_value=holds)):
                quotes = [(c.source, c.target, c.price) for c in op._city_offer_page(demands, plan)]
            reasons = [(k, list(v.items())) for k,v in op.failures.items()]
            results.append((quotes, reasons, groups, list(op.work.items())))
        assert results[0] == results[1], (step, event)
        digest.update(json.dumps(results[0], separators=(',', ':')).encode())
        totals['page_targets'] += len(page)
        totals['offers'] += len(quotes)
        totals['rejection_entries'] += sum(len(items) for _,items in reasons)
    return dict(seed=seed, pages=1024, totals=totals, ordered_sha256=digest.hexdigest())


if __name__ == '__main__':
    print(json.dumps(check(), indent=2))

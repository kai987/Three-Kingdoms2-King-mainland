"""Exercise coordinated source selection against its separate per-channel paths.

Use the candidate checkout. These are temporary, synthetic quote inputs, not
campaign runs. No candidate mutates the game or spends resources here.
"""
from collections import Counter
import json
from random import Random
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from seasons import load
from test_remake_transport_coordination import CoordinationTests
from remake import (grain_dispatch, regional_procurement, supply_sources,
                    transport_capacity)


def check(original, regional):
    seed = 460017
    random = Random(seed)
    outcomes = Counter()
    owner = 'wei'
    for capacity in (False, True):
        game = CoordinationTests().recovery(capacity=capacity, regional_market_rules_version=301)
        state = game.state
        state.phase = 'ai'
        city = max((c for c in state.cities.values() if c.owner == owner),
                   key=lambda c: len(c.roster.officer_ids))
        key = city.id
        ids = city.roster.officer_ids
        pool = state.extension['logistics']
        policy = pool['cities'][key]['policy']
        policy.update(enabled=True, reserve_grain=0)
        city.grain = 120000
        for case in range(256):
            policy['reserve_officers'] = random.randrange(len(ids)+1)
            state.extension['officer_actions'] = {str(i):state.turn for i in ids if random.randrange(5)==0}
            pool['receipts'] = {str(i):state.turn+1 for i in ids if random.randrange(7)==0}
            for ident in ids:
                officer = state.officers[ident]
                officer.health = random.choice((0, 50, 100, 100))
                officer.troops = random.choice((0, 100, 100, 1000, 3000))
            if capacity:
                state.extension[transport_capacity.POOL]['dispatches'][key] = [
                    state.turn, int(case % 11 == 0) * transport_capacity.dispatch_limit(state)]
            else:
                pool['cities'][key]['last_dispatch_turn'] = state.turn if case % 11 == 0 else 0
            src = supply_sources.SupplySources(game,state,owner)
            # The independently built reference uses the same observed absence sets.
            src.absent_troops.update(i for i in ids if random.randrange(8)==0)
            src.absent_officers.update(i for i in ids if random.randrange(5)==0)
            src.assigned.update(i for i in ids if random.randrange(7)==0)
            budget = dict(minimum_export_floor=0, safety_reserve=2000, next_installment=300,
                          front=True, threatened=bool(case%2), reserved_grain=0,
                          active=sum(state.officers[i].troops for i in ids if i not in src.absent_troops))
            plan = SimpleNamespace(owner=owner, budgets={key:budget})
            args = (game, state, plan)
            expected = original._donors(*args, coordinated=True, context=src)
            shared = grain_dispatch._donors(*args, coordinated=True, context=src)
            assert expected == shared, (capacity, case)
            escorts = [row[1] for rows in shared[0].values() for row in rows]
            outcomes['ordinary_selected' if escorts else 'ordinary_blocked'] += 1
            args = (game,state,owner,city,src.activity,src.absent_officers,plan,src.posts)
            full = regional._entity(*args,automatic=True,coordinated=True)
            shared = regional_procurement._entity(*args,automatic=True,coordinated=True,context=src)
            assert full == shared, (capacity,case)
            outcomes['regional_selected' if full[0] else 'regional_blocked'] += 1
    assert len(outcomes)==4
    return dict(seed=seed, configurations=512, outcomes=outcomes)


if __name__ == '__main__':
    with TemporaryDirectory() as tmp:
        print(json.dumps(check(load(Path(tmp), 'A', 'grain_dispatch'),
                               load(Path(tmp), 'A', 'regional_procurement')), indent=2))

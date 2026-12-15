"""Untimed same-state checks. No worker, order or RNG is replaced."""
from collections import Counter, defaultdict
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'observer-enumeration'))
from enumeration import observe
from remake import (logistics, march_supply, regional_procurement as market,
                    supply_batch, supply_sources, transport_candidates, transport_capacity)
from remake.campaign import Campaign


def inspect(path):
    cls = transport_candidates.Pass
    sources = supply_sources.SupplySources
    batch = supply_batch.RouteBatch
    command, generate = Campaign.command, cls._city_routes
    price, options = batch.trip, market.Planner.options
    pick, ordinary = sources.pick, cls._ordinary
    stats, kept, uses = Counter(), {}, defaultdict(set)
    scope = zero = False
    proof, results = [], {}

    def step(game, name, *args, **kw):
        if name == 'observe_turn':
            stats.clear()
            kept.clear()
            uses.clear()
            proof.clear()
            turn = game.state.turn
        value = command(game, name, *args, **kw)
        if name == 'observe_turn':
            stats['distinct_trips'] = len(uses)
            stats['only_unfunded'] = sum(v == {True} for v in uses.values())
            stats['shared'] = sum(len(v) == 2 for v in uses.values())
            results[turn] = dict(counts=dict(stats), proof=sha256(repr(proof).encode()).hexdigest())
        return value

    def routes(op, *args, **kw):
        nonlocal scope
        scope = True
        try:
            yield from generate(op, *args, **kw)
        finally:
            scope = False

    def bids(planner, *args, **kw):
        safety = kw.get('coordination_safety')
        def quote(*legs):
            nonlocal zero
            # The original callback omits the budget. Read it from the
            # actual calling market loop at the point the callback is made.
            zero = sys._getframe(1).f_locals['ration_stock'] == 0
            try:
                return safety(*legs)
            finally:
                zero = False
        if safety and kw.get('route_batch'):
            kw['coordination_safety'] = quote
        return options(planner, *args, **kw)

    def trip(obj, out, back, ids, *, strict):
        if scope:
            op = obj.operation
            kept[id(op)] = op
            key = (id(op), supply_batch.direction(out), supply_batch.direction(back),
                   march_supply.ration_units(op.state, ids), march_supply.denominator(), strict)
            uses[key].add(zero)
            stats['batch_trip_calls'] += 1
            stats['unfunded_calls'] += zero
        return price(obj, out, back, ids, strict=strict)

    def reference(op):
        ref = cls(op.game, op.state, op.owner, efficient=op.efficient, features=op.features)
        ref.followup_targets = op.followup_targets
        return ref

    def reject(obj, demand, route, back):
        reason = shortcut(obj, demand, route, back)
        if reason is None:
            stats['fallback'] += 1
            return None
        caller = sys._getframe(1).f_locals
        assert caller['ration_stock'] == 0
        escort = caller['escort']
        op = reference(obj.operation)
        a = market._meal(obj.game, obj.state, route, escort)
        b = market._meal(obj.game, obj.state, back, escort, offset=a[0] if a else 0)
        assert a and b
        strict = demand.priority <= 2
        full = op.trip(route, back, [escort], strict=strict)
        assert full and full[3] > 0
        at = op._arrival(full[2] if strict else full[0])
        assert reason == ('source_rations' if demand.after(at) else 'too_late_or_already_covered')
        proof.append((op.owner,demand.key,escort,route['path'],back['path'],full[:4],at,reason))
        stats[reason] += 1
        stats['unfunded_checked'] += 1
        return reason

    def verify_free(ctx, state, city):
        first = city.id not in ctx._free
        actual = free(ctx,state,city)
        assert actual == transport_capacity.current_grain(state,city)
        stats['first_balance' if first else 'reused_balance'] += 1
        return actual

    def verify_pick(ctx,game,state,city,policy,absent,locked,key):
        actual = pick(ctx,game,state,city,policy,absent,locked,key)
        if scope:
            stats['escort_checks'] += 1
            expected = None
            present = sum(i not in absent and state.officers[i].alive and
                          state.officers[i].faction_id == city.owner for i in city.roster.officer_ids)
            if present > policy['reserve_officers']:
                ids = logistics._eligible(game,state,city,absent=(),automatic=True,capacity_checks=True)
                expected = min((i for i in ids if i not in absent and i not in locked),
                               key=lambda i: (state.officers[i].troops,key(i)),default=None)
            assert actual == expected
        return actual

    def counted(fn,name):
        def call(*args,**kw):
            if scope and sys._getframe(1).f_code is pick.__code__:
                stats[name] += 1
            return fn(*args,**kw)
        return call

    def verify_ordinary(op,demand,plan,raw,back,batch=None):
        got = ordinary(op,demand,plan,raw,back,batch)
        if scope and batch and op.lane_reasons is not None:
            ref = reference(op)
            scalar = ordinary(ref,demand,plan,raw,back)
            if got is None and scalar is not None:
                assert scalar.net == 0 and not scalar.gold and not ref._usable(scalar)
                assert ref.failures[demand.key] == {'too_late_or_already_covered':1}
                stats['empty_skipped'] += 1
            else:
                assert got == scalar
            stats['ordinary_checks'] += 1
        return got

    with ExitStack() as stack:
        def replace(obj,name,fn):
            stack.enter_context(patch.object(obj,name,fn,create=True))
        replace(Campaign,'command',step)
        replace(cls,'_city_routes',routes)
        replace(cls,'_ordinary',verify_ordinary)
        replace(market.Planner,'options',bids)
        replace(batch,'trip',trip)
        replace(sources,'pick',verify_pick)
        replace(supply_sources,'sorted',counted(sorted,'roster_sorts'))
        replace(supply_sources,'min',counted(min,'minimum_scans'))
        if hasattr(batch,'unfunded_reason'):
            shortcut, free = batch.unfunded_reason, sources.free_grain
            replace(batch,'unfunded_reason',reject)
            replace(sources,'free_grain',verify_free)
        rows = observe(path)
    return [dict(turn=r['turn'], save=r['save'], rng=r['rng'], **results[r['turn']]) for r in rows]


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    print(json.dumps(inspect(Path(sys.argv[1])),indent=2))

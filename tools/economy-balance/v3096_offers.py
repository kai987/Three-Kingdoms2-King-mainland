"""Dated local and neighbouring-city offers using the actual scheduler and return cost."""

from collections import defaultdict
from dataclasses import replace
from remake import (
    command_books,
    domestic,
    facilities,
    grain_dispatch,
    grain_market,
    logistics,
)
from remake import (
    transport_candidates as candidates,
    transport_coordination as scheduler,
    transport_demands,
)
from remake import winter_travel, strategic_granary
from remake.transport_allocation import order
from remake.transport_demands import Demand


def connected(game, state, target):
    return {
        b if a == target else a
        for leg in game._known_routes(state)
        for a, b in [(leg["from"], leg["to"])]
        if target in (a, b)
    }


def inspect_city(game, state, key, *, plan=None, full=True):
    city = state.cities[key]
    owner = city.owner
    plan = plan if plan is not None else scheduler._routing_plan(game, state, owner)
    b = plan.budgets[key]
    forecast = plan.cities[key]
    now = (state.turn - 1) * 10
    gaps = [(now + i * 10, n) for i, n in forecast.gaps if n and i <= 4]
    meal = forecast.timeline[0][1]
    # A stock probe prices a physical option even if no forecast demand exists.
    # It is never accepted by the policy. The first real deficit has absolute priority.
    call = bool(gaps)
    deadline, amount = gaps[0] if gaps else (now + 40, max(1, meal))
    need = Demand(
        owner,
        "city",
        key,
        2,
        deadline,
        amount,
        amount,
        installments=((deadline, amount),),
        channels=("local", "ordinary"),
    )
    features = state.extension[scheduler.POOL]["features"]
    operation = candidates.Pass(game, state, owner, efficient=True, features=features)
    buyers = [
        i
        for i in city.roster.officer_ids
        if state.extension["officer_actions"].get(str(i)) != state.turn
        and facilities._resident(game, state, city, i, working=True, healthy=True)
    ]
    book = command_books.remaining(state, owner)
    protected_books = scheduler._reserved_books(state, owner)
    available_books = book - protected_books
    raw_market = facilities.emergency_quote(game, state, city, amount)
    gold_hold = plan.commitments.amount(key, "gold")
    market = operation._market(need, plan, set())
    if market and market.gold > city.gold - b["wage_gold"] - gold_hold:
        batch = facilities._rule(game, "trade_batch_grain")
        qty = min(
            amount,
            max(0, city.gold - b["wage_gold"] - gold_hold)
            * batch
            // raw_market["rate"],
        )
        small = replace(need, remaining=qty)
        market = operation._market(small, plan, set()) if qty else None
    selectable = []
    if market and available_books >= market.command_books:
        selectable.append(market)
    source_records = {}
    trips = []
    neighbors = connected(game, state, key)
    groups, excluded = grain_dispatch._donors(
        game, state, plan, coordinated=True, reserve=features.get("reserve", False)
    )
    groups = {s: [d for d in group if d[0] in neighbors] for s, group in groups.items()}
    returns = {}
    raw, why = grain_dispatch._options(
        game,
        state,
        plan,
        [key],
        route_cache={},
        returns=returns,
        donors=(groups, {k: v for k, v in excluded.items() if k in neighbors}),
        reserve=features.get("reserve", False),
    )
    for src in sorted(neighbors):
        if src not in state.cities:
            continue
        orig = state.cities[src]
        rec = dict(owner=orig.owner, stock=orig.grain)
        if orig.owner == owner:
            bud = plan.budgets[src]
            rec.update(
                held=bud["reserved_grain"],
                food_floor=bud["minimum_export_floor"],
                safety=bud["safety_reserve"],
                raw_above_floor=max(
                    0, orig.grain - bud["reserved_grain"] - bud["minimum_export_floor"]
                ),
                blocker=excluded.get(src),
                present_roster=len(orig.roster.officer_ids),
                eligible=[d[1] for grp in groups.values() for d in grp if d[0] == src],
            )
        source_records[src] = rec
    for entry in raw[key]:
        src, escort, mode, road = entry[:4]
        back = returns[src, key, mode]
        trip = operation.trip(road, back, (escort,), strict=True)
        if not trip:
            trips.append(
                dict(
                    source=src,
                    escort=escort,
                    mode=mode,
                    path=road["path"],
                    reason="weather_not_safe",
                )
            )
            continue
        days, return_days, worst, cost, *_ = trip
        eta = operation._arrival(worst)
        # Price a late arrival too so physical limitations are quantifiable.
        extended = (
            need
            if eta < deadline
            else replace(need, deadline=eta + 10, installments=((eta + 10, amount),))
        )
        c = operation._ordinary(extended, plan, entry, back)
        payable = bool(c and c.load and c.conservative_net)
        reason = (
            "no_safe_load"
            if not payable
            else "after_meal"
            if eta >= deadline
            else "no_free_command_book"
            if available_books < c.command_books
            else "payable"
        )
        trips.append(
            dict(
                source=src,
                escort=escort,
                mode=mode,
                path=road["path"],
                days=days,
                latest_days=worst,
                arrival=eta,
                home=back["path"],
                return_days=return_days,
                rations=cost,
                load=c.load if c else 0,
                net=c.conservative_net if c else 0,
                floor=c.offer["floor"] if c else None,
                reason=reason,
            )
        )
        if reason == "payable":
            selectable.append(c)
    buyers_reason = (
        "no_free_command_book"
        if available_books < 1
        else "no_buyer"
        if not buyers
        else "empty_market"
        if not raw_market["market_stock"]
        else "no_treasury"
        if city.gold <= 0
        else "protected_treasury"
        if market is None
        else "payable"
    )
    info = dict(
        turn=state.turn,
        city=key,
        owner=owner,
        grain=city.grain,
        gold=city.gold,
        active=b["active"],
        reserves=city.reserves,
        residents=b["residents"],
        garrison=b["garrison"],
        wage_grain=b["wage_grain"],
        wage_gold=b["wage_gold"],
        held_grain=b["reserved_grain"],
        held_gold=gold_hold,
        books=book,
        committed_sortie_books=protected_books,
        eligible_buyers=buyers,
        market=raw_market,
        market_reason=buyers_reason,
        market_payable=market.load if market and available_books >= 1 else 0,
        market_gold=market.gold if market and available_books >= 1 else None,
        next_meal_including_due_wages=meal,
        forecast=forecast.timeline[:4],
        gaps=gaps,
        deadline=deadline if call else None,
        wharf_receipts=forecast.wharf_receipts,
        convoys=forecast.convoy_receipts,
        conditional=forecast.conditional_receipts,
        source_cities=source_records,
        routes=trips,
        route_blockers=dict(why[key]),
        need_visible=call,
    )
    return info, sorted(selectable, key=lambda c: order(c, efficient=True))

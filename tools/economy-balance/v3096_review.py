"""Diagnostic same-month local purchase: only spend physical cash, separately price the payroll floor."""

from remake import city_economy, command_books, domestic, facilities, strategic_granary
from remake import (
    transport_coordination as scheduler,
    transport_candidates,
    transport_demands,
)
from remake.officers import ref_sort_key
from remake.transport_allocation import Candidate


def funds(game, state, plan, city, amount, *, deadline=None, cash_only=False):
    key = city.id
    b = plan.budgets[key]
    close = state.day == 21
    income = dict(gold=0, grain=0)
    earned = maintenance = 0
    if close:
        date = state.year + (state.month == 12), state.month % 12 + 1
        income = city_economy.monthly_income(game, key, state, date=date)
        work = domestic._pool(state)["cities"][key]
        if work["income_month"] == domestic._month(state):
            earned = domestic._income_bonus(
                income, domestic._earned_income_units(work)
            )["gold"]
        maintenance = sum(
            r["monthly_maintenance"]
            for r in city_economy.frontier_outposts_view(
                game.catalog.data, state
            ).values()
            if r["sponsor_city"] == key
        )
    hold = plan.commitments.amount(key, "gold")
    free = max(
        0,
        min(
            city.gold - hold,
            city.gold - hold + income["gold"] + earned - maintenance - b["wage_gold"],
        ),
    )
    if cash_only:
        # Fixed sensitivity only: existing cash can buy food, but later payroll is at risk.
        free = max(0, city.gold - hold)
    batch = facilities._rule(game, "trade_batch_grain")
    full = facilities.emergency_quote(game, state, city, max(1, amount))
    offer = facilities.emergency_quote(
        game, state, city, min(amount, free * batch // full["rate"])
    )
    people = [
        i
        for i in city.roster.officer_ids
        if state.extension["officer_actions"].get(str(i)) != state.turn
        and facilities._resident(game, state, city, i, working=True, healthy=True)
    ]
    books = command_books.remaining(state, city.owner) - scheduler._reserved_books(
        state, city.owner
    )
    ok = (close or cash_only) and books > 0 and people and offer["grain"] > 0
    proof = dict(
        cash=city.gold,
        regular_gold=income["gold"],
        earned_gold=earned,
        maintenance=maintenance,
        senior_gold=hold,
        wages=b["wage_gold"],
        projected_free_cash=free,
        hard_market_grain=full["grain"],
        rate=full["rate"],
        stock=full["market_stock"],
        available_books=books,
        buyers=people,
        offered_grain=offer["grain"] if ok else 0,
        quote_gold=offer["gold"] if ok else 0,
    )
    if not ok:
        return proof, None
    now = (state.turn - 1) * 10
    demand = transport_demands.Demand(
        city.owner,
        "city",
        key,
        1,
        deadline or now + 10,
        amount,
        amount,
        created=state.turn,
        installments=((deadline or now + 10, amount),),
        channels=("local",),
    )
    buyer = min(
        people, key=lambda i: (-state.officers[i].profile.intellect, ref_sort_key(i))
    )
    n = offer["grain"]
    return proof, Candidate(
        demand,
        "local",
        key,
        key,
        (buyer,),
        "",
        now,
        now,
        n,
        n,
        n,
        0,
        0,
        0,
        command_books.cost("trade_grain"),
        n,
        offer["gold"],
    )


def next_gap(state, plan, key):
    row = plan.budgets[key]
    forecast = plan.cities[key]
    harvest, combined, _ = forecast.timeline[0]
    # At month-end the city ration bill occurs before payroll; ordinary convoys
    # unloaded at the same boundary are still unavailable when the city eats.
    next_meal = combined - (row["wage_grain"] if state.day == 21 else 0)
    free = max(0, state.cities[key].grain - row["reserved_grain"])
    before = forecast.wharf_receipts.get(1, 0)
    return max(0, next_meal - free - harvest - before)


def review(m, state, owner, phase, side):
    if (
        (phase, side) != ("urgent", "after")
        or state.day != 21
        or not command_books.can_spend(state, owner)
    ):
        return
    # This diagnostic exclusively tests a market blocked by the full static payroll floor.
    if not any(c.owner == owner and 0 < c.gold for c in state.cities.values()):
        return
    plan = scheduler._routing_plan(m.game, state, owner)
    options = []
    for key, b in plan.budgets.items():
        c = state.cities[key]
        if not 0 < c.gold <= b["wage_gold"] + plan.commitments.amount(key, "gold"):
            continue
        amount = next_gap(state, plan, key)
        if not amount:
            continue
        proof, choice = funds(m.game, state, plan, c, amount)
        info = dict(
            city=key,
            owner=owner,
            turn=state.turn,
            phase=phase,
            side=side,
            deadline=state.turn * 10,
            immediate_gap=amount,
            grain=c.grain,
            **proof,
        )
        m.quotes.append(info)
        if choice:
            options.append((choice, info))
    if options and m.mode == "review":
        choice, info = min(options, key=lambda p: (-p[0].load, p[0].gold, p[0].target))
        m.pay(state, choice, info)


def neighbour_review(m, state, owner, phase, side):
    """Last timely adjacent alternative when the current local offer is unavailable."""
    if (phase, side) != ("urgent", "after") or not command_books.can_spend(
        state, owner
    ):
        return
    from v3096_offers import inspect_city

    plan = scheduler._routing_plan(m.game, state, owner)
    options = []
    for key, forecast in plan.cities.items():
        gaps = [
            (ahead, miss) for ahead, miss in forecast.gaps if ahead <= 4 and miss > 0
        ]
        if not gaps or gaps[0][0] <= 1:
            continue
        info, choices = inspect_city(m.game, state, key, plan=plan)
        if info["market_payable"]:
            continue
        eligible = [
            c
            for c in choices
            if c.channel == "ordinary"
            and c.conservative_arrival + 10 >= c.demand.deadline
        ]
        if eligible:
            info.update(phase=phase, side=side)
            m.quotes.append(info)
            options.append((eligible[0], info))
    if options:
        c, info = min(
            options,
            key=lambda p: (
                p[0].demand.deadline,
                -p[0].conservative_net,
                p[0].rations,
                p[0].target,
            ),
        )
        m.pay(state, c, info)

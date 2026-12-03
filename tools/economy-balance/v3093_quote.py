"""Price an *unapproved contingency* from information available at a real outward stop."""

from heapq import heappop, heappush
from itertools import count

from remake import (
    faction_economy,
    historical_campaigns,
    march_supply,
    node_refill,
    route_hazards,
    route_network,
)
from remake import staging_supply, strategic_granary, winter_travel, winter_weather
from remake.logistics_rules import ceil_div


def placement(state, row, here):
    path = row["quote"]["path"]
    if here not in path[:-1] or state.cities[here].owner != row["owner"]:
        return None
    index = path.index(here)
    for pos in range(index + 1, len(path)):
        if pos == len(path) - 1 or state.cities[path[pos]].owner != row["owner"]:
            # The destination itself can never prove that its own loss is foreseeable.
            return (
                "last" if pos == index + 1 else "early" if pos == index + 2 else "rear",
                pos,
            )
    return None


class Accounts:
    def __init__(self, game, state, unit):
        self.state, self.unit = state, unit
        self.book = faction_economy.pending(
            state, unit["owner"], granary=strategic_granary.enabled(state)
        )
        self.floor = node_refill.Protection(game, state)
        self.cache = {}

    def city(self, key):
        if key not in self.cache:
            s, u = self.state, self.unit
            city = s.cities[key]
            own = city.owner == u["owner"]
            active = (
                [r for r in staging_supply.active(s) if r["city"] == key] if own else []
            )
            same = sum(
                r["reserved"]
                for r in active
                if r["army"] == u["id"]
                and r["route_day"] == u["supply"]["route_days"]
                and key == march_supply.current_city(u)
            )
            staged = sum(r["reserved"] for r in active)
            other = sum(
                r.amount
                for r in self.book.held.values()
                if own
                and r.source_city_id == key
                and r.resource_type == "grain"
                and not r.plan_id.startswith("march:")
            )
            meal = self.floor.meal(city).grain
            free = max(0, city.grain - meal - staged - other) if own else 0
            self.cache[key] = dict(
                city=key,
                owner=city.owner,
                stock=city.grain,
                meal=meal,
                own_claim=same,
                other_staging=staged - same,
                other_contracts=other,
                above_promises=free,
                strategic_label=strategic_granary.reserve_grain(s, city) if own else 0,
                normal_entitlement=max(
                    0, min(same, city.grain - meal - (staged - same) - other)
                )
                if own
                else 0,
            )
        return self.cache[key]


def escape(game, state, row, accounts, pivot, rear, *, calendar, independent):
    """Minimum ration cost back to the designated, presently owned rear city. Known roads only.
    Calendar projection changes public seasonal leg pricing, never future state or weather."""
    year, month, _ = calendar
    edges = {}
    for raw in game._known_routes(state):
        if not route_network.available(raw, year, month):
            continue
        for a, b in ((raw["from"], raw["to"]), (raw["to"], raw["from"])):
            if a in state.cities and b in state.cities:
                edges.setdefault(a, []).append((raw, b))
    visited = set()
    ranks = count()
    pending = [(0, 0, next(ranks), pivot, (), ())]
    while pending:
        weight, days, _, place, path, legs = heappop(pending)
        if place in visited:
            continue
        visited.add(place)
        if legs and place == rear and state.cities[place].owner == row["owner"]:
            return dict(
                month=month,
                year=year,
                city=place,
                path=[pivot, *path],
                days=days,
                weight=weight,
                grain=ceil_div(
                    weight * march_supply.ration_units(state, row["officers"]),
                    march_supply.book_denominator(row["supply"]),
                ),
                available=accounts.city(place)["above_promises"],
                risks=[
                    dict(
                        id=l["id"],
                        mode=l["mode"],
                        days=l["days"],
                        hazard=l.get("hazard"),
                    )
                    for l in legs
                ],
            )
        for raw, nxt in edges.get(place, ()):
            if nxt in visited or not historical_campaigns.transit_allowed(
                state, row["owner"], state.cities[nxt].owner
            ):
                continue
            if independent and state.cities[nxt].owner != row["owner"]:
                continue
            if not route_hazards.route_allowed(game.catalog.data, raw, place, nxt):
                continue
            leg = route_hazards.evaluate_leg(game.catalog.data, raw, place, nxt, month)
            q = game._quote([place, nxt], [leg])
            d, w, blocked = winter_travel.checkpoint_forecast(game, state, q)
            if not blocked:
                heappush(
                    pending,
                    (
                        weight + w,
                        days + d,
                        next(ranks),
                        nxt,
                        (*path, nxt),
                        (*legs, leg),
                    ),
                )
    return None


def quote(game, state, row, here, role, pivot_index, ordinary_weight):
    book = row["supply"]
    tick = book["clock_tick"] + 1
    accounts = Accounts(game, state, row)
    store = accounts.city(here)
    path = row["quote"]["path"]
    i = path.index(here)
    end = path[pivot_index]
    legs = row["quote"]["routes"][i:pivot_index]
    outward = game._quote(path[i : pivot_index + 1], legs)
    days, _, blocked = winter_travel.checkpoint_forecast(game, state, outward)
    # Protect the complete original outward installment before paying anything extra.
    next_own = next(
        (
            j
            for j in range(i + 1, pivot_index + 1)
            if state.cities[path[j]].owner == row["owner"]
        ),
        pivot_index,
    )
    q = game._quote(path[i : next_own + 1], row["quote"]["routes"][i:next_own])
    _, weight, closed = winter_travel.checkpoint_forecast(game, state, q)
    unit_count = march_supply.ration_units(state, row["officers"])
    divisor = march_supply.book_denominator(book)
    ordinary = max(
        0, ceil_div(unit_count * ordinary_weight - book["credit_units"], divisor)
    )
    to_pivot = max(0, ceil_div(unit_count * weight - book["credit_units"], divisor))
    info = dict(
        tick=tick,
        turn=state.turn,
        unit=row["id"],
        birth=row["mission"]["departure_turn"],
        kind=row["kind"],
        owner=row["owner"],
        city=here,
        role=role,
        pivot=end,
        pivot_owner=state.cities[end].owner,
        target=row["mission"]["target"],
        crew=list(row["officers"]),
        troops=unit_count - 100 * len(row["officers"]),
        store=store,
        ordinary=ordinary,
        outward_priced_to=path[next_own],
        outward_cost=to_pivot,
        bag=book["remaining"],
        capacity=min(
            march_supply.LIMIT - book["remaining"],
            march_supply.LIMIT - book["received"],
        ),
        days_to_pivot=days,
        credit=book["credit_units"],
    )
    if closed or blocked or days is None or ordinary > book["remaining"]:
        return dict(info, reason="blocked_or_unfunded_outbound", amount=0)
    now = (state.year, state.month, state.day)
    future = winter_weather.date_at(game.catalog.data, tick + days)
    rear = path[pivot_index - 1]

    def prices(calendar):
        open_route = escape(
            game, state, row, accounts, end, rear, calendar=calendar, independent=False
        )
        secured = escape(
            game, state, row, accounts, end, rear, calendar=calendar, independent=True
        )
        return open_route, secured

    current_open, current_secure = prices(now)
    future_open, future_secure = (
        (current_open, current_secure) if now[:2] == future[:2] else prices(future)
    )
    current = current_secure or current_open
    forecast = future_secure or future_open
    info.update(
        rear=rear,
        current_open=current_open,
        future_open=future_open,
        return_uses_allied_or_neutral=not bool(current_secure and future_secure),
    )
    if not current or not forecast:
        return dict(
            info,
            reason="no_known_return_quote",
            current=current,
            forecast=forecast,
            amount=0,
        )
    # Integer credit and the portion already paid for normal travel are counted once.
    target = ceil_div(
        unit_count * (weight + max(current["weight"], forecast["weight"]))
        - book["credit_units"],
        divisor,
    )
    request = max(0, target - book["remaining"])
    amount = max(0, min(request, info["capacity"], store["above_promises"]))
    return dict(
        info,
        current=current,
        forecast=forecast,
        arrival_calendar=future,
        requested=request,
        amount=amount,
        reason="payable"
        if amount
        else "already_provisioned"
        if not request
        else "source_or_bag_limit",
    )

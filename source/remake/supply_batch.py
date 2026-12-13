"""One synchronous comparison of fresh city lanes across supply channels."""
from . import logistics, logistics_rules as rules, transport_capacity
from . import winter_forecast, winter_travel, winter_weather


class RouteBatch:
    """The scheduler owns the policy books and their route objects for this read.

    Entries of a directed pair are complete when first priced. The book may
    subsequently grow by other pairs. Never retain a batch between orders.
    """
    def __init__(self, operation):
        self.operation = operation
        game, state = operation.game, operation.state
        self.game = game
        self.state = state
        self.options = {}
        self.capacity = {}
        self.legs = {}
        self.journeys = {}
        self.cargo = {}
        self.parts = {}
        self.calendar = None if winter_weather.movement(state) else winter_forecast.ClearCalendar(game, state)

    def choices(self, source, target, policy, quotes):
        # Each (sea, special) policy has a separate book. Direction matters
        # for current, access roads and the fastest legal way home.
        key = id(quotes), source.id, target.id, policy['allow_sea'], policy['allow_special']
        if key not in self.options:
            self.options[key] = quotes, logistics._safe_options(
                self.game, self.state, source, target, policy, quotes=quotes)
        return self.options[key][1]

    def profile(self, route):
        key = id(route)
        if key not in self.capacity:
            self.capacity[key] = route, transport_capacity.physical(
                self.game, self.state, route, stages=self.legs)
        return self.capacity[key][1]

    def trip(self, route, back, ids, *, strict):
        # The same escort may serve three channels. Only share the physical
        # price within this enumeration, never its affordability or deadline.
        key = id(route), id(back), tuple(ids), strict
        if key not in self.journeys:
            self.journeys[key] = route, back, self.operation.trip(
                route, back, ids, strict=strict, calendar=self.calendar)
        else:
            self.operation.work['trip_cache_hits'] += 1
        return self.journeys[key][2]

    def calm_parts(self, route):
        key = id(route)
        if key not in self.parts:
            travel_rules = self.game.catalog.data['travel_rules']
            parts = []
            for leg in route['routes']:
                stages = rules.located_parts(leg, travel_rules, self.legs)
                parts.extend((mode, ticks) for mode, ticks, _ in stages)
            if sum(ticks for _, ticks in parts) != route['days'] * rules.DAY_TICKS:
                raise ValueError('Logistics stages must cover the quoted days')
            self.parts[key] = route, tuple(parts)
        return self.parts[key][1]

    def shipment(self, route, needed, limit):
        # Caller has already applied channel-specific capacity and risk gates.
        # Resolve the dated loss vector once for every integer search.
        if not needed or not limit:
            return 0, 0
        key = id(route)
        if key not in self.cargo:
            if self.calendar is None:
                self.cargo[key] = route, winter_travel.cargo_weights(self.game, self.state, route, 0)
            else:
                rates = rules._daily_cargo_weights(self.calm_parts(route), 0, route['days'])
                self.cargo[key] = route, (True, rates)
        calm, rates = self.cargo[key][1]
        if rates is None:
            return limit, 0
        project = rules._project_cargo if calm else winter_travel._apply_cargo
        return rules.minimum_shipment(needed, limit, lambda n: project(n, 0, rates)[0])

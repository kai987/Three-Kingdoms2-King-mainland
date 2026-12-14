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
        self.outlooks = {}
        self.clear_prices = None
        self.options = {}
        self.capacity = {}
        self.legs = {}
        self.journeys = {}
        self.cargo = {}
        self.parts = {}
        self.calm = not winter_weather.movement(state)
        self.physical = transport_capacity.enabled(state, 'physical_capacity')
        self.automatic = transport_capacity.automation(state, operation.owner)
        self.sources = operation.sources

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

    def outlook(self, route, offset=0):
        """One read-only expected forecast per directed object and departure.

        A conservative trip must certify both legs at their own offsets.
        No view or issued order receives this internal forecast by reference.
        """
        key = id(route), offset
        if key not in self.outlooks:
            result = self.clear_prices.get(route, offset) if self.clear_prices else None
            if result is None:
                result = winter_forecast.estimate(self.game, self.state, route, start_in=offset)
            self.outlooks[key] = route, result
        return self.outlooks[key][1]

    def cargo_limit(self, policy, route, rations, available, room, *, automatic):
        """Only this scalar is consumed by ordinary donor and allocation probes."""
        profile = self.profile(route)
        maximum = transport_capacity.policy_limit(self.state, self.operation.owner, policy, profile,
                                                  automatic=automatic)
        return transport_capacity.effective_cargo(profile['physical_capacity'], rations, maximum, available, room)

    def nominal(self, route, grain):
        # Initial ordinary sorting uses undated, non-winter losses. Reuse
        # physical stages, never the weather-adjusted delivery quantity.
        if not route['routes']:
            return logistics.projected_grain(self.game, route, grain)
        rates = rules._daily_cargo_weights(self.calm_parts(route), 0, route['days'])
        return rules._project_cargo(grain, 0, rates)[0]

    def trip(self, route, back, ids, *, strict):
        # The same escort may serve three channels. Only share the physical
        # price within this enumeration, never its affordability or deadline.
        key = id(route), id(back), tuple(ids), strict
        if key not in self.journeys:
            self.journeys[key] = route, back, self.operation.trip(
                route, back, ids, strict=strict, batch=self)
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
            if not self.calm:
                self.cargo[key] = route, winter_travel.cargo_weights(self.game, self.state, route, 0)
            else:
                rates = rules._daily_cargo_weights(self.calm_parts(route), 0, route['days'])
                self.cargo[key] = route, (True, rates)
        calm, rates = self.cargo[key][1]
        if rates is None:
            return limit, 0
        project = rules._project_cargo if calm else winter_travel._apply_cargo
        return rules.minimum_shipment(needed, limit, lambda n: project(n, 0, rates)[0])

"""One synchronous comparison of fresh city lanes across supply channels."""
from . import logistics, logistics_rules as rules, transport_capacity
from . import march_supply, winter_forecast, winter_transport, winter_travel, winter_weather


def direction(route):
    return tuple((leg['id'], leg['from'], leg['to'], leg['days'],
                  leg.get('water_days'), leg.get('embark_days')) for leg in route['routes'])


class RouteFacts:
    """Directed physical quantities scoped to a verified supply route book.

    Store physical prices by load, never staff eligibility, funds or order state.
    Object keys retain their immutable routes so identities cannot be recycled.
    """
    def __init__(self):
        self.outlooks = {}
        self.capacity = {}
        self.legs = {}
        self.parts = {}
        self.cargo = {}
        self.meals = {}
        self.directions = {}
        self.ranked = {}
        self.trips = {}
        self.provisions = {}
        self.windows = {}
        self.open_legs = {}
        self.clear_prices = None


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
        facts = getattr(operation, 'route_facts', None) or RouteFacts()
        self.outlooks = facts.outlooks
        self.clear_prices = facts.clear_prices
        self.options = {}
        self.capacity = facts.capacity
        self.legs = facts.legs
        self.ranked = facts.ranked
        self.journeys = facts.trips
        self.prices = facts.provisions
        self._single_units = {}
        self.divisor = march_supply.denominator()
        self.cargo = facts.cargo
        self.parts = facts.parts
        self.meals = facts.meals
        self.directions = facts.directions
        self.windows = facts.windows
        self.open_legs = facts.open_legs
        self.calm = not winter_weather.movement(state)
        self.physical = transport_capacity.enabled(state, 'physical_capacity')
        self.automatic = transport_capacity.automation(state, operation.owner)
        self.sources = operation.sources

    def directed(self, route):
        key = id(route)
        if key not in self.directions:
            self.directions[key] = route, direction(route)
        return self.directions[key][1]

    def market_terms(self, route):
        # A calm port wait uses the remainder of a ten-day turn. Store
        # the weight only. The officer and the rounding unit are live.
        key = id(route)
        if key not in self.meals:
            days = route['days']
            base = sum(rules.MARCH_SUPPLY_PERCENT[m] * t for m, t in self.calm_parts(route))
            self.meals[key] = route, (days, base + (-days) % 10 * rules.RATION_SCALE)
        return self.meals[key][1]

    def choices(self, source, target, policy, quotes):
        # Each (sea, special) policy has a separate book. Direction matters
        # for current, access roads and the fastest legal way home.
        policy_key = policy['allow_sea'], policy['allow_special']
        pair = source.id, target.id
        key = id(quotes), pair, policy_key
        if key not in self.options:
            # Only share completed pairs from the scheduler's append-only
            # book. A partial lookup in another dictionary is batch-local.
            book = self.operation.routes.get(policy_key)
            shared = book is not None and book[0] is quotes and pair in book[1]
            if shared and key in self.ranked:
                rows = self.ranked[key][1]
            else:
                rows = tuple(logistics._safe_options(
                    self.game, self.state, source, target, policy, quotes=quotes))
                if shared:
                    self.ranked[key] = quotes, rows
            self.options[key] = quotes, list(rows)
        return self.options[key][1]

    def units(self, ids):
        # This batch ends before any order. A new batch always reads troop
        # strength again, even when the same officer and route are selected.
        if len(ids) != 1:
            return march_supply.ration_units(self.state, ids)
        ident = ids[0]
        if ident not in self._single_units:
            self._single_units[ident] = march_supply.ration_units(self.state, ids)
        return self._single_units[ident]

    def provisions(self, ids, outward, returning, *, reserves=0):
        # Only the outbound leg carries reserves. Each leg rounds separately.
        key = (self.units(ids), self.divisor, reserves,
               outward['total_ration_weight'], returning['total_ration_weight'])
        if key not in self.prices:
            self.prices[key] = winter_transport.seasonal_meals(
                self.state, ids, outward, returning, reserves=reserves)
        return self.prices[key]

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

    def _window(self, route):
        key = id(route)
        if key not in self.windows:
            self.windows[key] = route, winter_forecast.unfrozen_window(
                self.game, self.state, route, self.open_legs)
        return self.windows[key][1]

    def unfunded_reason(self, demand, route, back):
        # Any real escort consumes a positive amount even without troops.
        # A missing or unsafe return and a missed meal outrank affordability.
        # Keep the ordinary path whenever either direction can freeze.
        window = self._window(route)
        if not window or not self._window(back):
            return None
        op = self.operation
        early, late = window
        # Remaining installments only decrease with later arrival.
        if op._needed(demand, op._arrival(late)):
            return 'source_rations'
        if not op._needed(demand, op._arrival(early)):
            return 'too_late_or_already_covered'
        # Only the outward arrival can now change the reason. The return
        # fits the forecast horizon at any offset, even for strict pricing.
        days = self.outlook(route)['expected_arrival_days']
        if demand.priority <= 2:
            pressure = self.clear_prices.get(route, 0) if self.clear_prices else None
            if pressure is None:
                pressure = winter_forecast.estimate(self.game, self.state, route, conservative=True)
            days = max(days, pressure['expected_arrival_days'])
        return ('source_rations' if op._needed(demand, op._arrival(days))
                else 'too_late_or_already_covered')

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
        rates = (self._shipment_weights(route)[1] if self.calm else
                 rules._daily_cargo_weights(self.calm_parts(route), 0, route['days']))
        return rules._project_cargo(grain, 0, rates)[0]

    def trip(self, route, back, ids, *, strict):
        # Both route objects are retained by the dated book. Eligibility,
        # remaining demand and affordability stay with the caller.
        key = id(route), id(back), self.units(ids), self.divisor, strict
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

    def _shipment_weights(self, route):
        key = id(route)
        if key not in self.cargo:
            if not self.calm:
                self.cargo[key] = route, winter_travel.cargo_weights(self.game, self.state, route, 0)
            else:
                rates = rules._daily_cargo_weights(self.calm_parts(route), 0, route['days'])
                self.cargo[key] = route, (True, rates)
        return self.cargo[key][1]

    def shipment(self, route, needed, limit):
        # Caller has already applied channel-specific capacity and risk gates.
        if not needed or not limit:
            return 0, 0
        calm, rates = self._shipment_weights(route)
        if rates is None:
            return limit, 0
        project = rules._project_cargo if calm else winter_travel._apply_cargo
        return rules.minimum_shipment(needed, limit, lambda n: project(n, 0, rates)[0])

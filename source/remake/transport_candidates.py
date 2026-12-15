"""Compare executable grain offers without spending campaign resources."""
from collections import Counter, defaultdict
from itertools import chain

from . import army_relief, command_books, facilities, grain_dispatch, granary_planning, logistics
from . import logistics_rules, logistics_strategy, regional_market, strategic_granary, transport_capacity, transshipment
from . import march_supply, monsoon_followup
from . import winter_climate, winter_forecast, winter_transport, winter_travel, winter_weather
from .errors import GameError
from .travel import reading_marches
from .officers import ref_sort_key
from .transport_allocation import Candidate, order
from . import supply_sources, supply_batch

MAX_OFFERS = 5
SHORTLIST = 8
BOOK = command_books.cost('dispatch_transport')
BUY = command_books.cost('trade_grain')


class _LaneReasons(dict):
    """Channel counts during pricing, ordered occurrences for later page reads."""
    __slots__ = ('ordered',)

    def __missing__(self, reason):
        return 0

    def seal(self):
        # All channel writers increment by one. Preserve multiplicity even
        # when several modes or channels give the same reason.
        self.ordered = (tuple(self) if sum(self.values()) == len(self) else
                        tuple(reason for reason, n in self.items() for _ in range(n)))
        return self.ordered


class Pass:
    """Keep routes within one turn phase; rebuild resource eligibility after a debit."""

    def __init__(self, game, state, owner, *, efficient, features=None):
        self.game, self.state, self.owner = game, state, owner
        self.now = army_relief._calendar_tick(state)
        self.arrivals = {}
        self.efficient = efficient
        self.routes = {}
        self.trips = {}
        self.trip_weather = None
        self.failures = defaultdict(Counter)
        self.work = Counter()
        self.features = features or {}
        self.prepared_directions = {}
        self.route_query = self._search_routes if self.features.get('route_reuse') else None
        self.cargo_profiles = {} if self.route_query else None
        self.city_offers = None
        self.next_plan()

    def next_plan(self):
        self.route_facts = None
        self.sources = None
        self.network = self.regional = None
        self.donor_rows = {}
        self.donor_pages = {}
        self.priced_demand = None
        self.remaining_by_date = {}
        self.absent_buyers = None
        self.followup_targets = None
        self.lane_reasons = None
        self.failures.clear()

    def _search_routes(self, game, state, owner, pairs, policy):
        # One scheduler phase changes money, stock and escorts. Its routes,
        # calendar, weather and territorial access do not change. Adjacency
        # stays private to each policy-filtered graph.
        return logistics._supply_routes(game, state, owner, pairs, policy,
                                        prepared_directions=self.prepared_directions)

    def _army_routes(self, game, state, owner, pairs, policy):
        signature = policy['allow_sea'], policy['allow_special']
        quotes, visited = self.routes.setdefault(signature, ({}, set()))
        missing = set(pairs) - visited
        if missing:
            quotes.update(self._search_routes(game, state, owner, sorted(missing), policy))
            visited.update(missing)
        self.work['relief_route_cache_hits'] += len(pairs) - len(missing)
        return quotes

    def trip(self, quote, back, ids, *, strict, batch=None):
        game, state = self.game, self.state
        # The pass owns one dated road/weather snapshot. Re-read carried
        # strength before using any total. Wallets, personnel availability,
        # demand and free transport slots are checked by the current offer.
        directed = batch.directed if batch else supply_batch.direction
        units = batch.units(ids) if batch else march_supply.ration_units(state, ids)
        key = directed(quote), directed(back), units, march_supply.denominator(), strict
        if key in self.trips:
            self.work['trip_cache_hits'] += 1
            return self.trips[key]
        seasonal = winter_climate.forecast_enabled(state)
        if not seasonal or not self.route_query:
            days, return_days = (winter_travel.quote_days(game, state, leg) for leg in (quote, back))
        facts, conservative = None, None
        if seasonal:
            if batch:
                facts = batch.outlook(quote)
                returning = batch.outlook(back, facts['expected_arrival_days'])
            else:
                facts = winter_forecast.estimate(game, state, quote)
                returning = winter_forecast.estimate(game, state, back, start_in=facts['expected_arrival_days'])
            if any(result['bounded'] or result['currently_blocked'] for result in (facts, returning)):
                self.trips[key] = None
                return None
            days, return_days = facts['expected_arrival_days'], returning['expected_arrival_days']
            if strict:
                clear = batch.clear_prices if batch else None
                conservative = clear.get(quote, 0) if clear else None
                if conservative is None:
                    conservative = winter_forecast.estimate(game, state, quote, conservative=True)
                conservative_days = max(days, conservative['expected_arrival_days'])
                conservative_back = clear.get(back, conservative_days) if clear else None
                if conservative_back is None:
                    conservative_back = winter_forecast.estimate(game, state, back, start_in=conservative_days,
                                                                conservative=True)
                if conservative['bounded'] or conservative_back['bounded']:
                    self.trips[key] = None
                    return None
                if conservative_back['total_ration_weight'] > returning['total_ration_weight']:
                    returning = dict(returning, total_ration_weight=conservative_back['total_ration_weight'])
                return_days = max(return_days, conservative_back['expected_arrival_days'])
            else:
                conservative_days = days
            outbound = facts
            if conservative is not None and conservative['total_ration_weight'] > facts['total_ration_weight']:
                outbound = dict(facts, total_ration_weight=conservative['total_ration_weight'])
            meals = (batch.provisions(ids, outbound, returning) if batch else
                     winter_transport.seasonal_meals(state, ids, outbound, returning))
            protected = meals[2]
        else:
            conservative_days = days
            protected = logistics.escort_rations(game, state, ids, quote, back)
        result = days, return_days, conservative_days, protected, facts, conservative
        self.trips[key] = result
        self.work['measured_trips'] += 1
        return result

    def _arrival(self, days):
        # Warehouse food is settled before deliveries at a turn boundary.
        if days not in self.arrivals:
            self.arrivals[days] = self.now + max(1, logistics_rules.ceil_div(days, 10)) * 10
        return self.arrivals[days]

    def _needed(self, demand, arrival):
        # Quotes for one immutable request can land on the same meal boundary.
        # Replaced installments or a new plan always start a fresh lookup.
        if self.priced_demand is not demand:
            self.priced_demand = demand
            self.remaining_by_date.clear()
        if arrival not in self.remaining_by_date:
            self.remaining_by_date[arrival] = demand.after(arrival)
        return self.remaining_by_date[arrival]

    def _usable(self, candidate):
        demand = candidate.demand
        if candidate.gold and not demand.remaining and demand.gold:
            return True
        at = candidate.conservative_arrival if demand.priority <= 2 else candidate.arrival
        remaining = self._needed(demand, at)
        if not remaining or not candidate.net:
            self._reasons(demand, candidate.source)['too_late_or_already_covered'] += 1
            return False
        if self.efficient and demand.priority >= 4 and candidate.mode:
            effective = min(candidate.net, remaining)
            if effective <= candidate.rations or (
                    effective < strategic_granary.RULES['minimum_load'] and candidate.period >= 30):
                self._reasons(demand, candidate.source)['below_economic_load'] += 1
                return False
        if (self.features.get('economics') and demand.kind in ('storage', 'military_candidate', 'front_reserve')
                and candidate.mode and candidate.days >= 20
                and min(candidate.net, remaining) < 1000):
            self._reasons(demand, candidate.source)['deferred_small_long_haul'] += 1
            return False
        return True

    def _market(self, demand, plan, buyers):
        game, state = self.game, self.state
        key = demand.target
        city = state.cities[key]
        floor = plan.budgets[key]['wage_gold']
        amount = min(demand.remaining, plan.cities[key].monthly * 2)
        if not amount or not facilities._ready(state, self.owner):
            return None
        offer = facilities.emergency_quote(game, state, city, amount)
        if offer['gold'] > city.gold - floor:
            batch = facilities._rule(game, 'trade_batch_grain')
            amount = min(amount, max(0, city.gold - floor) * batch // offer['rate'])
            offer = facilities.emergency_quote(game, state, city, amount)
        if not offer['grain']:
            self._reasons(demand, key)[offer['blocked_reason'] or 'market_stock_or_gold'] += 1
            return None
        if self.absent_buyers is None:
            self.absent_buyers = game._march_ids(state) | facilities._battle_ids(state)
        ids = [ident for ident in city.roster.officer_ids if ident not in buyers
               and state.extension['officer_actions'].get(str(ident)) != state.turn
               and facilities._resident(game, state, city, ident, working=True, healthy=True, absent=self.absent_buyers)]
        if not ids:
            self._reasons(demand, key)['no_eligible_buyer'] += 1
            return None
        ident = min(ids, key=lambda i: (-state.officers[i].profile.intellect, ref_sort_key(i)))
        return Candidate(demand, 'local', key, key, (ident,), '', self.now, self.now,
                         offer['grain'], offer['grain'], offer['grain'], 0, 0, 0, BUY, amount, offer['gold'])

    def _ordinary(self, demand, plan, raw, back, batch=None):
        source, escort, mode, quote, _, gross, _, floor, _ = raw
        game, state = self.game, self.state
        city, target = state.cities[source], state.cities[demand.target]
        ids = (escort,)
        price = batch.trip if batch else self.trip
        trip = price(quote, back, ids, strict=demand.priority <= 2)
        if trip is None:
            self._reasons(demand, source)['unsafe_weather_window'] += 1
            return None
        days, returning, worst, rations, forecast, pressure = trip
        arrival, conservative_arrival = self._arrival(days), self._arrival(worst)
        relevant = conservative_arrival if demand.priority <= 2 else arrival
        needed = self._needed(demand, relevant)
        floor += plan.budgets[source]['reserved_grain']
        available = city.grain - floor
        policy = (self.sources.policy(state, city, automatic=True) if self.sources else
                  transport_capacity.ai_policy(state, self.owner,
                      logistics._pool(state)['cities'][source]['policy'], automatic=True))
        if demand.priority >= 3 and strategic_granary.enabled(state):
            available = min(available, strategic_granary.available(state, city))
        if available < rations:
            self._reasons(demand, source)['insufficient_return_rations'] += 1
            return None
        gold = min(demand.gold, policy['max_gold'], max(0, city.gold -
                   max(policy['reserve_gold'], plan.budgets[source]['wage_gold'])))
        # Only paid gold on a gold-only request bypasses the grain test in
        # _usable. Preserve the earlier weather and return-ration failures.
        if self.lane_reasons is not None and not needed and (demand.remaining or not gold):
            self._reasons(demand, source)['too_late_or_already_covered'] += 1
            return None
        # Preserve the original shortlist and dated return checks. A grain
        # offer with no payable capacity would be rejected by _usable.
        physical = transport_capacity.enabled(state, 'physical_capacity')
        if physical:
            free = (self.sources.free_grain(state, city) if self.sources else
                    transport_capacity.current_grain(state, city))
            usable_stock = min(available, free - policy['reserve_grain'])
            if self.lane_reasons is not None and usable_stock <= rations and not gold:
                self._reasons(demand, source)['too_late_or_already_covered'] += 1
                return None
        inbound_stock = sum(value for t, value in plan.cities[target.id].receipts.items()
                            if t * 10 <= arrival - self.now)
        room = logistics.LIMIT - target.grain - inbound_stock
        maximum = min(gross, room, available - rations)
        if physical:
            cap = (batch.cargo_limit(policy, quote, rations, usable_stock, room, automatic=True)
                   if batch else transport_capacity.loading(game, state, self.owner, policy, quote, rations,
                                                          usable_stock, room, automatic=True)['max_cargo'])
            maximum = min(maximum, cap)
        if batch is not None:
            cargo, net = batch.shipment(quote, needed, max(0, maximum))
        else:
            cargo = logistics.gross_shipment(game, quote, needed, maximum, state=state) if maximum > 0 and needed else 0
            net = logistics.projected_grain(game, quote, cargo, state=state)
        if forecast is not None:
            net = min(net, winter_forecast.net_cargo(cargo, forecast))
        lower = min(net, winter_forecast.net_cargo(cargo, pressure)) if pressure is not None else net
        candidate = Candidate(demand, 'ordinary', source, target.id, ids, mode, arrival,
                         conservative_arrival, net, lower, cargo, rations, days, returning, BOOK,
                         dict(floor=floor, path=quote['path']), gold)
        return self._followup_quote(candidate, quote)

    def _followup_quote(self, candidate, route):
        if (candidate and self.followup_targets and candidate.demand.kind == 'city'
                and candidate.demand.priority >= 4 and candidate.target in self.followup_targets):
            return monsoon_followup.describe(self.game, self.state, candidate, route)
        return candidate

    def _market_route(self, demand, quote, trip, *, channel, mode, cargo, rations, books, officer):
        days, returning, worst, required, forecast, pressure = trip
        arrival, conservative = self._arrival(days), self._arrival(worst)
        if rations < required or not self._needed(demand, conservative if demand.priority <= 2 else arrival):
            self._reasons(demand, quote['source'])['insufficient_return_rations_or_time'] += 1
            return None
        net = quote['net'] if forecast is None else min(quote['net'], winter_forecast.net_cargo(cargo, forecast))
        lower = net if pressure is None else min(net, winter_forecast.net_cargo(cargo, pressure))
        return Candidate(demand, channel, quote['source'], quote['target'], (officer,), mode, arrival,
                         conservative, net, lower, cargo, rations, days, returning,
                         books, quote, quote.get('gold', 0))

    def _route_shortlist(self, rows):
        if self.features.get('diversity'):
            self.work['complete_route_checks'] += len(rows)
            return rows
        self.work['pruned_route_quotes'] += max(0, len(rows) - SHORTLIST)
        return rows[:SHORTLIST]

    def _granary_quote(self, network, row, demand, trip, batch=None):
        deadline = self.state.turn + max(1, (demand.deadline-self.now)//10)
        if trip and self.features.get('requote'):
            arrival = self._arrival(trip[2] if demand.priority <= 2 else trip[0])
            previous_rations = row['rations']
            if trip[3] > row['rations']:
                required = trip[3]
                limit = min(row['limit'], row['free']-required)
                updated = dict(row, rations=required, limit=limit)
                physical = row.get('capacity', {}).get('physical_capacity')
                if physical is not None:
                    limit = min(limit, physical-required)
                    updated.update(limit=limit)
                if limit <= 0:
                    self._reasons(demand, row.get('source'))['repriced_source_rations'] += 1
                    return None
                self.work['granary_requotes'] += 1
                row = updated
            quote = network.shipment(row, self._needed(demand, arrival), deadline, batch=batch)
            if quote and row['rations'] > previous_rations and logistics_strategy.observed():
                logistics_strategy.observe('forecast_requote', self.state, owner=demand.owner, channel='granary',
                    source=row.get('source'), target=demand.target, previous_rations=previous_rations,
                    protected_rations=row['rations'], load_limit=row['limit'], conservative_arrival=arrival,
                    demand_deadline=demand.deadline)
            return quote
        return network.shipment(row, self._needed(demand, self._arrival(row['days'])), deadline, batch=batch)

    def _reasons(self, demand, source):
        if self.lane_reasons is not None:
            return self.lane_reasons[source, demand.target]
        return self.failures[demand.key]

    def _ordinary_sources(self, plan, sources, reserve):
        """Classify only requested cities, once until the next order.

        A later page may need a wider or overlapping set. Recover the
        original budget order even if a narrow page was visited first.
        """
        if sources is not None:
            sources = frozenset(sources)
        if sources in self.donor_pages:
            return self.donor_pages[sources]
        keys = plan.budgets.keys() if sources is None else sources
        missing = keys - self.donor_rows.keys()
        if missing:
            groups, failures = grain_dispatch._donors(
                self.game, self.state, plan, coordinated=True, reserve=reserve,
                context=self.sources, sources=missing)
            for signature, rows in groups.items():
                for row in rows:
                    self.donor_rows[row[0]] = signature, row
            for key, reason in failures.items():
                self.donor_rows[key] = None, reason
        if not missing or len(missing) != len(keys):
            groups, failures = defaultdict(list), {}
            for key in plan.budgets:
                if key not in keys:
                    continue
                signature, value = self.donor_rows[key]
                if signature is None:
                    failures[key] = value
                else:
                    groups[signature].append(value)
        self.donor_pages[sources] = groups, failures
        return groups, failures

    def _city_routes(self, demands, plan, *, sources=None):
        game, state, owner = self.game, self.state, self.owner
        active = [d for d in demands if d.kind not in ('march', 'convoy', 'transshipment')]
        if not active:
            return
        if self.features.get('incremental') and self.sources is None:
            self.sources = supply_sources.SupplySources(game, state, owner)
        # Small repricings can use a warm physical book. Keep independent
        # queries and detailed channel observers on their scalar path.
        batch = None
        shared = self.route_facts if self.lane_reasons is not None else None
        if (sources is not None and (len(sources) > 2 or shared is not None) and self.route_query
                and winter_climate.forecast_enabled(state) and winter_weather.stage(state) >= 2):
            batch = supply_batch.RouteBatch(self)
            if batch and batch.calm and self.city_offers is not None and batch.clear_prices is None:
                batch.clear_prices = winter_forecast.ClearPrices(game, state)
                if shared is not None:
                    shared.clear_prices = batch.clear_prices
        price = batch.trip if batch else self.trip
        accepted = {d.target: d for d in active}
        returns = {}
        outstanding = [d.target for d in active if d.remaining or d.gold]
        reserve = self.features.get('reserve', False)
        donors = None
        if self.features.get('incremental'):
            donors = self._ordinary_sources(plan, sources, reserve) if outstanding else ({}, {})
        # The page cache has already read the bounded arrival history and
        # pending procurement ledger for this exact plan.
        receipts = self.city_offers if self.lane_reasons is not None else None
        ordinary, blocked = grain_dispatch._options(
            game, state, plan, outstanding, route_cache=self.routes, returns=returns,
            donors=donors, reserve=reserve, route_query=self.route_query, lane_reasons=self.lane_reasons,
            batch=batch, reverse=receipts.reverse if receipts else None)
        granular = [d.target for d in active if 'granary' in d.channels]
        if granular and strategic_granary.enabled(state, 'proactive'):
            network = self.network or granary_planning.Network(game, state, owner, plan, automatic=True,
                                                               quote_only=True, context=self.sources)
            network.route_cache = self.routes
            if self.route_query:
                network.route_query = self.route_query
            if self.features.get('incremental'):
                self.network = network
                network.rejected.clear()
            strategic = network.collect(granular, sources=sources, lane_reasons=self.lane_reasons, urgent_targets={d.target for d in active if d.priority <= 2},
                                        include_return=True, batch=batch)
        else:
            network, strategic = None, {}
        regional = ((self.regional or regional_market.Planner(game, state, owner, decision=plan, automatic=True,
                                             include_routes=True, coordinated=True, reuse_sources=self.features.get('incremental', False),
                                             context=self.sources))
                    if regional_market.pricing.stage(state) >= regional_market.pricing.PROCUREMENT
                    and command_books.can_spend(state, owner, BUY + BOOK) else None)
        if regional is not None:
            regional.routes = self.routes
            if self.route_query:
                regional.route_query = self.route_query
            if self.features.get('incremental'):
                self.regional = regional
        regional_page = {}
        if regional is not None and self.sources and self.route_query and facilities._ready(state, owner):
            targets = [(state.cities[d.target], d.deadline - self.now) for d in accepted.values()
                       if 'regional' in d.channels and d.remaining]
            if len(targets) > 1:
                regional_page = regional.prepare_page(targets, sources, reserve)
        assigned = self.sources.assigned if self.sources is not None else {
                    ident for row in state.extension['ai_strategy'].get(owner, {}).get('orders', ())
                    if row['march_id'] is None and row['departure_turn'] >= state.turn for ident in row['officers']}
        for key, demand in accepted.items():
            if 'local' in demand.channels and (sources is None or key in sources):
                candidate = self._market(demand, plan, assigned)
                if candidate is not None:
                    yield candidate
            self.failures[demand.key].update(blocked.get(key, {}))
            routes = sorted(ordinary.get(key, ()), key=lambda row: (row[3]['days'], -row[6], row[0], row[2]))
            for raw in self._route_shortlist(routes):
                candidate = self._ordinary(demand, plan, raw, returns[raw[0], key, raw[2]], batch)
                if candidate and self._usable(candidate):
                    yield candidate
            if network is not None:
                self.failures[demand.key].update(network.rejected[key])
                rows = sorted(strategic.get(key, ()), key=lambda row: (row['days'], -row['limit'], row['source'], row['mode']))
                for row in self._route_shortlist(rows) if self.features else rows[:SHORTLIST]:
                    trip = None
                    if self.features.get('requote'):
                        trip = price(row['route'], row['return_quote'], [row['escort']],
                                     strict=demand.priority <= 2)
                        if trip is None:
                            self._reasons(demand, row['source'])['unsafe_weather_window'] += 1
                            continue
                    quote = self._granary_quote(network, row, demand, trip, batch)
                    if not quote:
                        continue
                    if trip is None:
                        trip = price(row['route'], row['return_quote'], [quote['escort']], strict=demand.priority <= 2)
                    result = (self._market_route(demand, quote, trip, channel='granary', mode=quote['mode'],
                              cargo=quote['load'], rations=quote['rations'], books=BOOK, officer=quote['escort'])
                              if trip else None)
                    if result and self._usable(result):
                        yield self._followup_quote(result, row['route'])
            if regional is not None and 'regional' in demand.channels and demand.remaining:
                requested = min(plan.cities[key].monthly * 2, demand.remaining)
                safety = None
                if self.features.get('requote'):
                    def safety(outbound, backward, escort):
                        trip = price(outbound, backward, [escort], strict=demand.priority <= 2)
                        if not trip:
                            return None
                        return trip[3], self._needed(demand, self._arrival(trip[2] if demand.priority <= 2 else trip[0]))
                quotes, rejected = regional.options(state.cities[key], requested, sources=sources, lane_reasons=self.lane_reasons, deadline=demand.deadline-self.now,
                                                    coordination_safety=safety, recovery_reserve=reserve,
                                                    prepared=regional_page.get(key), route_batch=batch,
                                                    supply_demand=demand if batch and safety else None)
                self.failures[demand.key].update(rejected)
                for quote in self._route_shortlist(quotes) if self.features else quotes[:SHORTLIST]:
                    conflict = (receipts.conflicts(state, quote) if receipts is not None else
                                regional_market.conflicts(state, quote))
                    if conflict:
                        self._reasons(demand, quote['source'])['active_market_order'] += 1
                        continue
                    a, b = regional.route_details[quote['token']]
                    trip = price(a, b, [quote['actor']], strict=demand.priority <= 2)
                    result = (self._market_route(demand, quote, trip, channel='regional', mode=quote['route_mode'],
                              cargo=quote['cargo'], rations=quote['escort_rations'], books=BOOK+BUY,
                              officer=quote['actor']) if trip else None)
                    if result and self._usable(result):
                        yield result

    def _city_offer_page(self, demands, plan):
        # Detailed channel instrumentation observes the original batched probes.
        cache = self.city_offers
        if cache is None or not facilities._ready(self.state, self.owner) or any(f() for f in (
                logistics_strategy.observed, strategic_granary.observed, transport_capacity.observed)):
            yield from self._city_routes(demands, plan)
            return
        active = {d.target: d for d in demands if d.kind not in ('march', 'convoy', 'transshipment')}
        if not active:
            return
        state = self.state
        books = command_books.remaining(state, self.owner)
        gates = books >= BOOK, books >= BUY + BOOK
        if cache.plan is not plan or cache.dirty:
            cache.refresh(state, self.owner, plan)
        groups, by_target = defaultdict(list), defaultdict(list)
        for target, demand in active.items():
            missing = []
            offers = by_target[target]
            blockers = []
            matched = demand
            for source in plan.budgets:
                entry = cache.lanes.get((source, target))
                if entry is None or entry[1] != gates or (entry[0] is not matched and entry[0] != demand):
                    missing.append(source)
                    continue
                # A batch writes the same immutable demand into each priced
                # lane. Only skip equality for an object already matched here.
                matched, _, rows, reasons = entry
                if rows:
                    offers.extend(rows)
                if reasons:
                    blockers.append(reasons.ordered)
            if blockers:
                self.failures[demand.key].update(chain.from_iterable(blockers))
            if len(missing) < len(plan.budgets):
                self.work['reused_city_candidates'] += len(offers)
            if missing:
                groups[tuple(missing)].append(demand)

        for sources, batch in groups.items():
            fresh = defaultdict(list)
            reasons = self.lane_reasons = defaultdict(_LaneReasons)
            try:
                for row in self._city_routes(batch, plan, sources=frozenset(sources)):
                    fresh[row.source, row.target].append(row)
            finally:
                self.lane_reasons = None
            for demand in batch:
                target = demand.target
                rows = by_target[target]
                blockers = []
                for source in sources:
                    key = source, target
                    offers, blocked = fresh.get(key, ()), reasons.get(key, ())
                    cache.lanes[key] = demand, gates, offers, blocked
                    if offers:
                        rows.extend(offers)
                    if blocked:
                        blockers.append(blocked.seal())
                if blockers:
                    self.failures[demand.key].update(chain.from_iterable(blockers))
        for target in active:
            yield from by_target[target]

    def _relief(self, demands, plan, army, convoys):
        game, state = self.game, self.state
        marches = {d.target: d for d in demands if d.kind == 'march'}
        stranded = [d for d in demands if d.kind == 'convoy']
        if not (marches or stranded):
            return
        if marches and self.route_query:
            army.route_query = self._army_routes
        for key, budget in plan.budgets.items():
            city = state.cities[key]
            if not logistics._pool(state)['cities'][key]['policy']['enabled']:
                continue
            if marches:
                choices, reason = army.candidates(city, budget=budget, targets=marches)
                if not choices and reason:
                    for demand in marches.values():
                        self.failures[demand.key][reason] += 1
                for q in choices:
                    need = marches[q['march_id']]
                    rel = q['relief']
                    # The engine permits recovery after a missed first meal.
                    # Keep that partial recovery separate from on-time relief.
                    yard = q.get('conservative_eta', rel['eta_tick'])
                    if yard > need.deadline + army_relief.MAX_LATE_DAYS:
                        self.failures[need.key]['unsafe_weather_window'] += 1
                        continue
                    yield Candidate(need, 'army', key, q['city'], tuple(q['officers']), q['route_mode'],
                                    rel['eta_tick'], q.get('conservative_eta', rel['eta_tick']),
                                    rel['estimated_net'], q.get('conservative_net', rel['estimated_net']),
                                    q['max_grain'], q['cost_grain'], rel['eta_tick']-self.now,
                                    rel['return_days'], BOOK, (q, army, budget))
            for demand in stranded:
                quote, reason = convoys.quote(city, convoys.targets[demand.target], budget=budget)
                if quote is None:
                    self.failures[demand.key][reason] += 1
                    continue
                rel = quote['relief']
                trip = self.trip(quote['quote'], quote['return_quote'], quote['officers'], strict=True)
                if trip is None or quote['rations'] < trip[3] or self.now + trip[2] > demand.deadline:
                    self.failures[demand.key]['unsafe_weather_window'] += 1
                    continue
                lower = min(rel['net'], winter_forecast.net_cargo(quote['grain'], trip[5])) if trip[5] else rel['net']
                yield Candidate(demand, 'convoy', key, rel['meeting'], tuple(quote['officers']), quote['mode'],
                                rel['eta'], self.now + trip[2], rel['net'], lower, quote['grain'], quote['rations'],
                                trip[0], trip[1], BOOK, quote)

    def _transshipment(self, demands, plan):
        game, state = self.game, self.state
        for demand in demands:
            if demand.kind != 'transshipment':
                continue
            row = transshipment._plans(state)[str(demand.target)]
            for stage, source in enumerate(row['hubs'], 1):
                option = transshipment._quote(game, state, row, stage, source, needed=demand.remaining)
                if option['blocked']:
                    self.failures[demand.key][option['blocked']] += 1
                    continue
                finish = transshipment._deadline(game, state, row, stage, option)
                if finish is None or finish >= min(row['original_deadline'], row['promise']):
                    self.failures[demand.key]['too_late_or_already_covered'] += 1
                    continue
                lots = sum(lot['available'] for lot in option['lots'])
                amount = min(demand.remaining, option['max_cargo'], lots-option['rations'])
                if amount <= 0:
                    self.failures[demand.key]['source_safety'] += 1
                    continue
                net = logistics.projected_grain(game, option['quote'], amount, state=state)
                yield Candidate(demand, 'transshipment', source, option['target'], (option['officer'],), option['mode'],
                                self.now+(finish-state.turn)*10, self.now+(finish-state.turn)*10,
                                net, net, amount, option['rations'], option['days'],
                                winter_travel.quote_days(game, state, option['back']), BOOK,
                                dict(action='dispatch', plan=row['id'], stage=stage, source=source,
                                     officer=option['officer'], grain=amount))

    def build(self, demands, plan, army, convoys, rejected):
        if self.state.extension.get(monsoon_followup.FIELD) and self.followup_targets is None:
            self.followup_targets = monsoon_followup.receiving_targets(self.state, self.owner, plan)
        results = defaultdict(list)
        if self.features:
            for demand in demands:
                self.failures.pop(demand.key, None)
        else:
            self.failures.clear()
        possible = chain(self._city_offer_page(demands, plan), self._relief(demands, plan, army, convoys),
                         self._transshipment(demands, plan))
        with (reading_marches(self.game, self.state), strategic_granary.quote_commitments(self.state),
              logistics_rules.reuse_cargo_profiles(self.cargo_profiles),
              winter_travel.candidate_quotes(self.game, self.state) as weather_snapshot):
            if self.route_query:
                book = supply_sources.route_book(self.game, self.state, self.owner, weather_snapshot)
                if book is not self.routes and (book is not None or isinstance(self.routes, supply_sources.RouteBook)):
                    self.routes = book if book is not None else {}
                    self.prepared_directions.clear()
                    if self.city_offers is not None:
                        self.city_offers.lanes.clear()
                # A new route book replaces all of its derived prices. Its
                # lifetime ends at phase exit or a change to the date, weather,
                # active roads, ownership, permissions, mode or grain scale.
                self.route_facts = None
                if book is not None and self.city_offers is not None:
                    if book.facts is None:
                        book.facts = supply_batch.RouteFacts()
                    self.route_facts = book.facts
            if self.trip_weather is not weather_snapshot:
                if self.city_offers is not None:
                    self.city_offers.lanes.clear()
                self.trips.clear()
                self.trip_weather = weather_snapshot
            for row in possible:
                self.work['candidate_count'] += 1
                if row.key not in rejected:
                    results[row.demand.key].append(row)
        selected = []
        for rows in results.values():
            rows.sort(key=lambda row: order(row, efficient=self.efficient))
            self.work['pruned_candidates'] += max(0, len(rows) - MAX_OFFERS)
            selected.extend(_alternatives(rows) if self.features.get('diversity') else rows[:MAX_OFFERS])
        return selected


def _alternatives(ranked):
    if len(ranked) <= MAX_OFFERS:
        return ranked
    chosen, rest = [], []
    sources = set()
    for row in ranked:
        if row.source in sources:
            rest.append(row)
            continue
        chosen.append(row)
        sources.add(row.source)
        if len(chosen) == MAX_OFFERS:
            return chosen
    alternatives = {(row.source, row.mode, row.escorts) for row in chosen}
    remaining = []
    for row in rest:
        identity = row.source, row.mode, row.escorts
        if identity in alternatives:
            remaining.append(row)
        else:
            chosen.append(row)
            alternatives.add(identity)
        if len(chosen) == MAX_OFFERS:
            return chosen
    return chosen + remaining[:MAX_OFFERS-len(chosen)]


def commit(game, state, candidate):
    """Return the actual convoy, immediate receipt or retained market purchase."""
    c, demand = candidate, candidate.demand
    owner = demand.owner
    command_books.require(state, owner, c.command_books)
    source, target = state.cities[c.source], state.cities[c.target]
    if source.owner != owner or target.owner != owner:
        raise GameError('輸送城市已易主。')
    if c.channel == 'local':
        quote = facilities.emergency_quote(game, state, source, c.offer)
        if quote['grain'] != c.load or quote['gold'] != c.gold:
            raise GameError('市場報價已變更。')
        result = facilities.buy_emergency_grain(game, state, c.source, c.escorts[0], owner, c.offer)
        return None, result['grain'], 0
    if c.channel == 'regional':
        item = regional_market.start(game, state, c.offer, automatic=True)
        return item['convoy'], 0, item['purchased'] if item['convoy'] is None else 0
    if c.channel == 'granary':
        priority = 'winter' if demand.kind == 'winter' else 'proactive'
        reserved = strategic_granary.reserve_order(state, owner, c.offer, priority)
        try:
            row = strategic_granary.launch(game, state, reserved, c.offer)
        except GameError as error:
            strategic_granary._finish(state, reserved, 'cancelled', str(error))
            raise
        return row['id'], 0, 0
    if c.channel == 'transshipment':
        ident = logistics._pool(state)['next_id']
        transshipment.execute(game, state, c.offer, owner)
        return ident, 0, 0

    cargo = dict(grain=c.load, gold=c.gold, reserves=0)
    payload = dict(source=c.source, target=c.target, route_mode=c.mode, officers=list(c.escorts), cargo=cargo)
    if c.channel == 'army':
        _, army, budget = c.offer
        payload['target_march'] = demand.target
        row = logistics.dispatch(game, state, payload, owner, relief_planner=army, donor_budget=budget)
    elif c.channel == 'convoy':
        payload['target_convoy'] = demand.target
        row = logistics.dispatch(game, state, payload, owner, convoy_relief_quote=c.offer)
    else:
        if source.grain - c.load - c.rations < c.offer['floor']:
            raise GameError('來源糧倉已低於保護存量。')
        row = logistics.dispatch(game, state, payload, owner, emergency_grain=c.rations,
                                 coordination_offer=c.offer)
    return row['id'], 0, 0

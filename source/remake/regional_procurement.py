"""Legal directed route and landed-cost quotes for existing city markets."""
from collections import Counter, defaultdict
from hashlib import sha256

from . import (army_relief, command_books, domestic, economic_regions, facilities,
               grain_market, historical_campaigns, logistics, logistics_rules, logistics_strategy, march_supply,
               market_pricing, staging_supply, transport_capacity, winter_travel, winter_weather)

BASE = 1_000
COMMERCIAL_SHARE = 25


def landed_cents(gold, extra_grain, reference_price, net, other_gold=0):
    """Hundredths of gold per 1,000 delivered grain, rounded to nearest."""
    if net <= 0:
        return None
    mills = (gold + other_gold) * BASE + extra_grain * reference_price
    return (mills * 100 + net // 2) // net


def quota_left(state, city, direction):
    ledger = market_pricing.pool(state)
    used = ledger['quotas'].get(city, {}).get(direction, 0)
    return max(0, grain_market.row(state,city)['monthly_supply'] * COMMERCIAL_SHARE // 100 - used)


def role_scores(city, market, budget, *, legal_modes=(), contacts=0):
    """Update overlapping roles from current budgets and already quoted links."""
    def ratio(value, scale):
        return min(100,max(0,value)*100//max(1,scale))

    supply, fixed = market['monthly_supply'], budget.get('fixed',0)
    agriculture = ratio(budget.get('regular',0),2*fixed)
    export = ratio(budget.get('exportable',0),max(fixed,supply))
    purchasing = ratio(city.gold,max(1,supply//50))
    replenishment = ratio(market['stock'],supply)
    return dict(agricultural_output=(agriculture+export+replenishment)//3 if contacts else 0,
        commercial_purchase=(purchasing+replenishment+ratio(budget.get('regular_gold',0),city.gold)
                             + min(100,contacts*25))//4,
        military_consumption=(ratio(budget.get('garrison',0),fixed)
                              + ratio(-budget.get('net',0),fixed))//2,
        transport_connection=min(100,contacts*15+len(legal_modes)*15),
        strategic_stock=ratio(city.grain,budget.get('target',0)) if budget.get('months')==12 else 0)


def _meal(game, state, quote, escort, *, offset=0, batch=None):
    if batch is not None and batch.calm:
        days, weight = batch.market_terms(quote)
    else:
        terms = _priced_meal_terms(game, state, quote, offset)
        if terms is None:
            return None
        days, weight, wait_weight = terms
        if batch is None:
            units = march_supply.ration_units(state, [escort])
            budget = army_relief.ration_budget(units, weight, wait_weight, 0)
            return days, budget.outbound + budget.wait
        weight += wait_weight
    # Both calm and weather-adjusted meals start with zero credit. The
    # combined journey and wait cost is exactly one cumulative ceiling.
    units = march_supply.ration_units(state, [escort])
    return days, logistics_rules.ceil_div(units * weight,
                                          march_supply.denominator() * logistics_rules.RATION_SCALE)


def _priced_meal_terms(game, state, quote, offset):
    # Reprice the escort from live troops; only the physical journey and
    # port wait are shared across sources quoting the same directed lane.
    forecasts = winter_travel._planning_forecasts(game, state, quote)
    key = 'market_leg', min(offset, 10)
    if forecasts is not None and key in forecasts:
        terms = forecasts[key]
    else:
        terms = _meal_terms(game, state, quote, offset)
        if forecasts is not None:
            forecasts[key] = terms
    return terms


def _meal_terms(game, state, quote, offset):
    if winter_weather.movement(state):
        days, weight, ice = winter_travel.checkpoint_forecast(game,state,quote)
        if ice is not None or days is None or winter_travel.route_risk(game,state,quote,days+offset):
            return None
        wait = (-days) % 10
        region = game.catalog.climate.cities[quote['path'][-1]]['climate_region_id']
        wait_weight=wait*winter_travel.wait_rate(state,region)
    else:
        days=quote['days']
        parts=logistics_rules.plan(quote,march_supply.travel_rules(game))
        weight=logistics_rules.weight(parts)
        wait_weight=(-days)%10*logistics_rules.RATION_SCALE
    return days, weight, wait_weight


def _entity(game, state, owner, source, active, absent, decision, posts, *,
            automatic, coordinated=False, recovery_reserve=False, context=None):
    policy = (context.policy(state, source, automatic=automatic) if context else
              transport_capacity.ai_policy(state,owner,logistics._pool(state)['cities'][source.id]['policy'],
                                           automatic=automatic))
    blocker = context.blocker(state, source) if context else transport_capacity.dispatch_blocker(state, source, active)
    if blocker:
        return None, 'source_transport_busy'
    if (coordinated and not policy['enabled']) or not policy['max_grain'] or not policy['max_officers']:
        return None, 'source_policy'
    if automatic and historical_campaigns.hold_longyou_garrison(game,state,source):
        return None, 'source_defence'
    if context and coordinated and automatic:
        # The common eligibility helper already excludes the ruler and active
        # war plans. Regional purchases still reserve both appointees.
        escort = context.lightest(game, state, source, policy, absent,
                                   {posts.get('civil'), posts.get('military')}, logistics._key)
        if escort is None:
            return None, 'no_escorts'
    else:
        officers=[i for i in source.roster.officer_ids if i not in absent and state.officers[i].alive
                  and state.officers[i].faction_id==owner]
        if len(officers)<=policy['reserve_officers']:
            return None, 'no_escorts'
        locked={posts.get('civil'),posts.get('military')}
        if automatic:
            from . import escort_planning
            locked.update(escort_planning.assigned_to_war(state,source))
            locked.add(state.extension['leaders'].get(owner))
        eligible=[i for i in officers if i not in locked and state.officers[i].health>0
                  and logistics._pool(state)['receipts'].get(str(i),0)<=state.turn
                  and state.extension.get('civil_staff',{}).get('people',{}).get(i,{}).get('working',True)]
        if coordinated or transport_capacity.enabled(state):
            allowed=set(logistics._eligible(game,state,source,absent=absent,automatic=automatic,
                                            capacity_checks=coordinated))
            eligible=[i for i in eligible if i in allowed and logistics.escort_defence(
                game,state,source,[i],capacity_checks=coordinated,absent=absent if coordinated else None)]
        if not eligible:
            return None, 'no_escorts'
        escort=min(eligible,key=lambda i:(state.officers[i].troops,logistics._key(i)))
    budget=decision.budgets.get(source.id,{}) if decision is not None else {}
    if budget.get('threatened') and automatic:
        from .difficulty import get_settings
        if budget['active']-state.officers[escort].troops < min(budget['active'],get_settings(state)['min_guard_troops']):
            return None, 'source_defence'
    # Military budgets already include staging commitments. Subtract each
    # source reservation only once before checking the physical ration budget.
    from . import strategic_granary
    if context and strategic_granary.enabled(state):
        free = context.free_grain(state, source)
    else:
        free = context.unstaged(state, source) if context else staging_supply.available(state, source)
        if strategic_granary.enabled(state):
            free = min(free, strategic_granary.available(state, source))
    unreserved = min(free, source.grain - budget.get('reserved_grain', 0))
    floor = max(policy['reserve_grain'], budget.get('minimum_export_floor',0),
                budget.get('next_installment',0),
                budget.get('safety_reserve',0) if budget.get('threatened')
                or coordinated and (not recovery_reserve or budget.get('front')) else 0)
    return (source,policy,escort,max(0,unreserved-floor)), None


class Planner:
    """One demand pass. Path books are scoped to the unchanged route state."""

    def __init__(self, game, state, owner, *, decision=None, automatic=False, include_routes=False,
                 coordinated=False, reuse_sources=False, context=None):
        self.game, self.state, self.owner = game,state,owner
        self.decision, self.automatic = decision,automatic
        self.holdings = context.cities.values() if context else [c for c in state.cities.values() if c.owner==owner]
        self.active = context.activity if context else transport_capacity.activity(state)
        self.absent = context.absent_officers if context else game._march_ids(state) | facilities._battle_ids(state)
        self.posts = context.posts if context else domestic.appointments(state, owner)
        self.routes={}
        self.route_query=None
        self.work=Counter()
        self.route_details = {} if include_routes else None
        self.context = context
        self.coordinated = coordinated
        self._source_offers = {} if reuse_sources else None
        self._prices = {} if reuse_sources else None
        self._prepared_books = {}

    def _price(self, city):
        # Procurement pages only read the signed price. Discard this planner
        # before an order can change market stock, funds or the calendar.
        if self._prices is None:
            return market_pricing.snapshot(self.game, self.state, city)
        if city not in self._prices:
            self._prices[city] = market_pricing.snapshot(self.game, self.state, city)
        return self._prices[city]

    def _route_book(self, target, candidates):
        groups=defaultdict(list)
        for city,policy,*_ in candidates:
            groups[policy['allow_sea'],policy['allow_special']].append((city.id,policy))
        for preferences, entries in groups.items():
            key = preferences if self.coordinated else (target.id, preferences)
            pairs={(city,target.id) for city,_ in entries}
            missing=pairs-self.routes.get(key,({},set()))[1]
            if missing:
                pair_list=sorted(missing | {(b,a) for a,b in missing})
                paths=(self.route_query or logistics._supply_routes)(
                    self.game,self.state,self.owner,pair_list,entries[0][1])
                stored,visited=self.routes.setdefault(key,({},set()))
                stored.update(paths)
                visited.update(pair for pair in (pair_list if self.coordinated else missing))
                self.work.update(route_searches=1,quotations=len(pair_list))
            else:
                self.work['cache_hits']+=1
        return {k: self.routes[k if self.coordinated else (target.id, k)][0] for k in groups}

    def _source_offer(self, city, purpose, protect_stock, recovery_reserve):
        game, state, owner = self.game, self.state, self.owner
        forecast=self.decision.cities.get(city.id) if self.decision is not None else None
        if self.automatic and forecast is not None and forecast.zero_in is not None:
            return None, 'source_demand'
        data=grain_market.row(state,city.id)
        floor=data['monthly_supply'] if self.automatic and (purpose=='trade' or protect_stock) else 0
        if data['stock'] <= floor:
            return None, 'source_stock'
        gold_floor = self.decision.budgets[city.id]['wage_gold'] if self.coordinated else 0
        available_gold = city.gold - gold_floor
        if available_gold <= 0:
            return None, 'source_gold'
        prices=self._price(city.id)
        cap=facilities._rule(game,'trade_max_batches') * facilities._rule(game,'trade_batch_grain')
        amount=min(data['stock']-floor,available_gold*BASE//prices['buy'],logistics.LIMIT-city.grain,cap)
        if self.automatic and purpose=='trade':
            amount=min(amount,quota_left(state,city.id,'buy'))
        if amount<=0:
            return None, 'source_gold' if available_gold * BASE < prices['buy'] else 'source_capacity'
        entity,reason=_entity(game,state,owner,city,self.active,self.absent,self.decision,self.posts,
                              automatic=self.automatic,coordinated=self.coordinated,
                              recovery_reserve=recovery_reserve, context=self.context)
        if reason:
            return None, reason
        _,policy,escort,ration_stock=entity
        return (city, policy, escort, ration_stock, amount, prices), None

    def _sources(self, target, source, sources, purpose, protect_stock, recovery_reserve, *, holdings=None):
        candidates, rejected = [], {}
        for city in self.holdings if holdings is None else holdings:
            if (city.id == target.id or source is not None and city.id != source
                    or sources is not None and city.id not in sources):
                continue
            if self._source_offers is None:
                offer, reason = self._source_offer(city, purpose, protect_stock, recovery_reserve)
            else:
                # The scheduler discards this planner after any order changes resources.
                key = (city.id, purpose, protect_stock, recovery_reserve)
                if key not in self._source_offers:
                    self._source_offers[key] = self._source_offer(city, purpose, protect_stock, recovery_reserve)
                offer, reason = self._source_offers[key]
            if reason:
                rejected[city.id] = reason
            elif offer[1]['target_city'] not in (None, target.id):
                rejected[city.id] = 'source_policy'
            else:
                candidates.append(offer)
        return candidates, rejected

    def prepare_page(self, targets, sources, recovery_reserve):
        """Prepare directed searches for the exact eligible lanes of one read-only page."""
        prepared, searches = {}, {}
        self._prepared_books.clear()
        # Repricing one or two changed donors may span every outstanding
        # destination. Filter once in holdings order, never in set order.
        holdings = self.holdings
        if sources is not None and len(sources) < len(holdings):
            holdings = tuple(c for c in holdings if c.id in sources)
            sources = None
        for target, deadline in targets:
            candidates, rejected = self._sources(target, None, sources, 'procurement', deadline > 30,
                                                 recovery_reserve, holdings=holdings)
            prepared[target.id] = candidates, rejected
            for city, policy, *_ in candidates:
                key = policy['allow_sea'], policy['allow_special']
                if key not in searches:
                    searches[key] = policy, set()
                searches[key][1].add((city.id, target.id))
                if self.coordinated:
                    if target.id not in self._prepared_books:
                        self._prepared_books[target.id] = candidates, {}
                    self._prepared_books[target.id][1][key] = None
        for key, (policy, pairs) in searches.items():
            stored, visited = self.routes.setdefault(key, ({}, set()))
            missing = pairs - visited
            if missing:
                needed = sorted(missing | {(b, a) for a, b in missing})
                stored.update(self.route_query(self.game, self.state, self.owner, needed, policy))
                visited.update(needed)
                self.work.update(route_searches=1, quotations=len(needed))
        # These are the exact forward and return books prepared above.
        # The planner is discarded at every order, including failed debits.
        for _, books in self._prepared_books.values():
            for key in books:
                books[key] = self.routes[key][0]
        return prepared

    def options(self, target, requested, *, source=None, purpose='procurement', deadline=None,
                coordination_safety=None, recovery_reserve=False, sources=None, lane_reasons=None, prepared=None, route_batch=None,
                supply_demand=None):
        game,state,owner=self.game,self.state,self.owner
        failures=Counter()
        if (market_pricing.stage(state)<market_pricing.PROCUREMENT or not facilities._ready(state,owner)
                or target.owner!=owner or not command_books.can_spend(state,owner,2)):
            return [], {'city_or_orders':1}
        candidates, rejected = (prepared if prepared is not None else self._sources(
            target, source, sources, purpose, deadline is None or deadline > 30, recovery_reserve))
        for key, reason in rejected.items():
            counts = failures if lane_reasons is None else lane_reasons[key, target.id]
            counts[reason] += 1
        self.work['candidate_sources']+=len(candidates)
        if not candidates:
            return [],dict(failures)
        page = self._prepared_books.get(target.id) if prepared is not None else None
        if page is not None and page[0] is candidates:
            network = page[1]
            self.work['cache_hits'] += len(network)
        else:
            network = self._route_book(target,candidates)
        destination=self._price(target.id)
        results=[]
        roles={}
        for city,policy,escort,ration_stock,amount,prices in candidates:
            counts = failures if lane_reasons is None else lane_reasons[city.id, target.id]
            quotes=network[policy['allow_sea'],policy['allow_special']]
            if route_batch is None:
                outward=logistics._safe_options(game,state,city,target,policy,quotes=quotes)
                backward=logistics._safe_options(game,state,target,city,policy,quotes=quotes)
            else:
                outward=route_batch.choices(city, target, policy, quotes)
                backward=route_batch.choices(target, city, policy, quotes)
            if not outward or not backward:
                counts['no_directed_round_trip']+=1
                continue
            market=grain_market.row(state,city.id)
            free_space=logistics.LIMIT-target.grain
            for mode,route in outward:
                if ration_stock == 0 and supply_demand is not None and route_batch is not None:
                    reason = route_batch.unfunded_reason(supply_demand, route, backward[0][1])
                    if reason:
                        counts[reason] += 1
                        continue
                # A calm batch always has a finite ordinary meal price. Its
                # dated round-trip minimum alone can already rule out a bid.
                # In bad weather preserve the earlier ice checks on both legs.
                calm = route_batch is not None and route_batch.calm
                if not calm:
                    meal = _meal(game, state, route, escort, batch=route_batch)
                    back = _meal(game, state, backward[0][1], escort,
                                 offset=meal[0] if meal else 0, batch=route_batch)
                    if not meal or not back:
                        counts['unsafe_ice'] += 1
                        continue
                demand = requested
                required = 0
                if coordination_safety is not None:
                    safety = coordination_safety(route, backward[0][1], escort)
                    if safety is None:
                        counts['unsafe_ice'] += 1
                        continue
                    required, remaining = safety
                    if not remaining:
                        counts['too_late_or_already_covered'] += 1
                        continue
                    if required > ration_stock:
                        counts['source_rations'] += 1
                        continue
                    demand = min(requested, remaining)
                if calm:
                    meal = _meal(game, state, route, escort, batch=route_batch)
                    back = _meal(game, state, backward[0][1], escort, offset=meal[0], batch=route_batch)
                days, outbound = meal
                previous_rations = logistics_rules.ceil_div((outbound+back[1])*110,100)
                protect = max(previous_rations, required)
                if protect>ration_stock:
                    counts['source_rations']+=1
                    continue
                cap=min(amount,policy['max_grain'],free_space)
                loading=None
                if transport_capacity.enabled(state,'physical_capacity'):
                    loading=transport_capacity.loading(game,state,owner,policy,route,protect,amount+protect,free_space,
                                                        automatic=self.automatic, profile=route_batch.profile(route) if route_batch else None)
                    cap=loading['max_cargo']
                if cap<=0:
                    counts['route_capacity' if loading is not None and free_space>0 else 'destination_capacity']+=1
                    continue
                risks=game._march_risks(route,None)
                if route_batch is None or risks or purpose=='trade':
                    parts=logistics_rules.plan(route,march_supply.travel_rules(game))
                if purpose=='trade':
                    project=lambda n:army_relief.net_cargo(game,route,n,parts=parts,risks=risks,state=state)
                    batch=facilities._rule(game,'trade_batch_grain')
                    market_room=grain_market.available(state,target.id,'sell')
                    if self.automatic:
                        market_room=min(market_room,quota_left(state,target.id,'sell'))
                    if market_room<batch:
                        counts['destination_market_full']+=1
                        continue
                    wanted=min(cap,requested or cap)
                    cargo=wanted//batch*batch
                    if cargo and project(cargo)>market_room:
                        gross,_=army_relief.shipment(game,route,market_room,cargo,parts,risks,state=state)
                        cargo=gross//batch*batch
                    net=project(cargo) if cargo else 0
                    sold=min(market_room,net)//batch*batch
                    if not sold:
                        counts['too_small_to_sell']+=1
                        continue
                else:
                    if route_batch is not None and not risks:
                        cargo,net=route_batch.shipment(route,demand,cap)
                    else:
                        cargo,net=army_relief.shipment(game,route,demand,cap,parts,risks,state=state)
                    sold=0
                if not net:
                    counts['no_net_delivery']+=1
                    continue
                gold=logistics_rules.ceil_div(cargo*prices['buy'],BASE)
                ref=destination['buy']
                cost=landed_cents(gold,outbound+back[1],ref,net)
                # The displayed sale projection is current only. Give the
                # automated decision a price buffer for the arrival month.
                sale=destination['sell']
                if self.automatic and purpose=='trade':
                    from .army_relief import projected_state
                    future=projected_state(state,(state.turn-1)*10+days)
                    season=facilities.MARKET_MONTHLY_ADJUSTMENTS[future.month-1]
                    sale=max(1,min(sale,destination['base_sell']+season+destination['adjustment'])-1)
                revenue=sold*sale//BASE
                econ_milli=(revenue-gold)*BASE-(outbound+back[1])*ref
                row=dict(source=city.id,target=target.id,owner=owner,actor=escort,
                         purpose=purpose,requested=requested or 0,cargo=cargo,net=net,
                         gold=gold,rate=prices['buy'],source_quote=prices['token'],reference_price=ref,
                         escort_rations=protect,expected_rations=outbound+back[1],return_rations=back[1],
                         days=days,return_days=back[0],arrival_turn=state.turn+logistics_rules.ceil_div(days,10),
                         deadline=deadline,timely=None if deadline is None else logistics_rules.ceil_div(days,10)*10<deadline,
                         route_mode=mode,route=route['path'],legs=[r['id'] for r in route['routes']],
                         route_types=sorted({r['mode'] for r in route['routes']}),estimated_loss=cargo-net,
                         source_region=economic_regions.region(city.id),target_region=economic_regions.region(target.id),
                         landed_cents=cost,sale_rate=sale,estimate_sale_grain=sold,estimated_revenue=revenue,
                         economic_result_milli=econ_milli)
                if protect > previous_rations and logistics_strategy.observed():
                    logistics_strategy.observe('forecast_requote', state, owner=owner, channel='regional',
                        source=city.id, target=target.id, previous_rations=previous_rations,
                        protected_rations=protect, load_limit=cap, quoted_cargo=cargo, quote_days=days)
                row['token']=sha256(repr(tuple(sorted(row.items()))).encode()).hexdigest()[:24]
                # These describe the same executable route and balances. They
                # are independent of the signed terms used by the purchase.
                row.update(source_stock=market['stock'],source_market_capacity=market['capacity'],
                    target_warehouse_room=free_space,transport_capacity=cap,return_route=backward[0][1]['path'],
                    return_route_types=sorted({leg['mode'] for leg in backward[0][1]['routes']}))
                if loading is not None:
                    row['capacity']=loading
                if self.route_details is not None:
                    self.route_details[row['token']] = route, backward[0][1]
                if self.decision is not None and city.id not in roles:
                    roles[city.id] = role_scores(city, market, self.decision.budgets[city.id],
                        legal_modes={leg['mode'] for _, q in outward for leg in q['routes']}, contacts=1)
                results.append(row)
        self.work['evaluations']+=1
        role='commercial_purchase' if purpose=='trade' else 'agricultural_output'
        if self.automatic and transport_capacity.enabled(state,'throughput_ranking'):
            def rank(row):
                wait=(-row['days'])%10+(-row['return_days'])%10
                return (row['timely'] is False,*transport_capacity.priority(row['net'],row['escort_rations'],
                    row['days'],row['return_days'],wait,1,logistics.RULES['receipt_turns'],row['landed_cents']),
                    -roles.get(row['source'],{}).get(role,0),row['source'],row['route_mode'])
            return sorted(results,key=rank),dict(failures)
        return sorted(results,key=lambda q:(q['timely'] is False,q['landed_cents'],-q['net'],q['days'],
            -roles.get(q['source'],{}).get(role,0),q['source'],q['route_mode'])),dict(failures)

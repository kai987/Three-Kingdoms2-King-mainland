"""Read-only budgets, dated city forecasts and command-local resource commitments."""
from collections import defaultdict
from dataclasses import dataclass, field, replace

from . import ai_core, city_economy, domestic, facilities, historical_campaigns
from . import logistics, logistics_rules, logistics_strategy, military_budget

HORIZON = 9


@dataclass(frozen=True)
class Commitment:
    plan_id: str
    faction_id: str
    source_city_id: str
    target_city_id: str
    amount: int
    priority: int
    created_turn: int
    expiration_turn: int
    resource_type: str = 'grain'

    @property
    def commitment_id(self):
        return (self.plan_id, self.source_city_id, self.resource_type)

    @property
    def kind(self):
        if self.plan_id.startswith('granary:'):
            return 'granary'
        if self.plan_id.startswith('relay:'):
            return 'relay'
        if self.plan_id.startswith('transshipment:'):
            return 'transshipment'
        return 'military'


@dataclass
class Commitments:
    """Only unspent grain/gold is reserved here. Live convoys own debited cargo."""
    held: dict = field(default_factory=dict)

    def amount(self, source, resource='grain'):
        return sum(row.amount for row in self.held.values()
                   if row.source_city_id == source and row.resource_type == resource)

    def reserve(self, item, stock):
        if (item.amount <= 0 or item.commitment_id in self.held
                or item.amount > stock - self.amount(item.source_city_id, item.resource_type)):
            return False
        self.held[item.commitment_id] = item
        return True

    def release(self, item):
        self.held.pop(item.commitment_id, None)

    def breakdown(self, source, *, capacity=None):
        amounts = defaultdict(int)
        for item in self.held.values():
            if item.source_city_id != source or item.resource_type != 'grain':
                continue
            amount = item.amount if capacity is None else min(item.amount, capacity)
            amounts[item.kind] += amount
            if capacity is not None:
                capacity -= amount
        return dict(amounts)


def pending(state, owner, *, granary=False, except_id=None, transshipment_tags=True):
    book = Commitments()
    from . import staging_supply, strategic_granary
    coordinate = granary and strategic_granary.enabled(state, 'coordination')

    def hold(item, city):
        if coordinate:
            if item.amount > 0:
                book.held.setdefault(item.commitment_id, item)
        else:
            book.reserve(item, city.grain)

    for row in staging_supply.active(state):
        if row['owner'] == owner:
            item = Commitment(f"march:{row['army']}:{row['route_day']}", owner,
                              row['city'], row['path'][-1], row['reserved'], 3,
                              row['turn'], row['expires']//10+1)
            hold(item, state.cities[row['city']])
    plan = state.extension['ai_strategy'].get(owner, {})
    for order in plan.get('orders', ()):
        source = state.cities.get(order['source'])
        target = state.cities.get(order['target'])
        if (order['march_id'] is not None or not order.get('provision')
                or not source or source.owner != owner or not target or target.owner == owner
                or historical_campaigns.allied(state, owner, target.owner)
                or order['departure_turn'] < state.turn):
            continue
        item = Commitment(f"{owner}:{plan['created_turn']}:{target.id}", owner,
                          source.id, target.id, order['provision'], 4,
                          plan['created_turn'], order['departure_turn'])
        hold(item, source)
    if granary:
        for row in strategic_granary.commitments(state, except_id=except_id):
            if row['owner'] != owner:
                continue
            item = Commitment(f"granary:{row['id']}", owner, row['source'], row['target'],
                              row['load']+row['rations'], 4, row['reserved_turn'],
                              row['reserved_turn']+strategic_granary.RULES['hold_turns'])
            hold(item, state.cities[row['source']])
        if strategic_granary.enabled(state,'relay'):
            from . import granary_relay
            for row in granary_relay.ready(state):
                if row['owner'] != owner:
                    continue
                item = Commitment(f"relay:{row['id']}",owner,row['hub'],row['target'],row['received'],
                                  4,row['received_turn'],row['deadline'])
                hold(item, state.cities[row['hub']])
    if transshipment_tags and 'transshipment' in state.extension:
        from . import transshipment
        for plan, batch in transshipment.tagged(state, owner):
            city = state.cities[batch['target']]
            item = Commitment(f"transshipment:{batch['convoy']}",owner,city.id,plan['target'],
                              batch['available'],1,batch['receipt']['turn'],plan['original_deadline'])
            hold(item, city)
    return book


@dataclass
class Forecast:
    monthly: int
    zero_in: int | None
    gaps: list
    reserve: int
    late_gap: int
    balances: list
    receipts: dict
    timeline: tuple
    room: int
    first_missing: int
    risky_receipts: dict = field(default_factory=dict)
    conditional_receipts: dict = field(default_factory=dict)
    convoy_receipts: list = field(default_factory=list)
    agricultural_risk: tuple[int, int] | None = None
    wharf_receipts: dict = field(default_factory=dict)


def balance(stock, timeline, deliveries=(), *, before_meals=None):
    """Deliveries arrive after the ration installment at the same turn."""
    extra = defaultdict(int)
    for eta, amount in deliveries:
        extra[eta] += amount
    gaps, balances, settled = [], [], []
    for ahead, (harvest, due, inbound) in enumerate(timeline, 1):
        if before_meals:
            stock = min(logistics.LIMIT, stock + before_meals.get(ahead, 0))
        available = min(logistics.LIMIT, stock + harvest)
        gaps.append((ahead, max(0, due - available)))
        remaining = max(0, available - due)
        settled.append(remaining)
        stock = min(logistics.LIMIT, remaining + inbound + extra[ahead])
        balances.append(stock)
    return gaps, balances, settled


def _forecast_months(game, state, city, row, turns, next_income):
    """Dated income and ration rules are shared with actual city settlement."""
    from . import winter_agriculture
    region = winter_agriculture.region_for(game, city.id) if winter_agriculture.planning_enabled(state) else None
    reserves = city.reserves
    opening = (state.day - 1) // 10
    for offset in range(3, opening + turns + 1, 3):
        year, month = divmod(state.year * 12 + state.month - 1 + offset // 3, 12)
        date = year, month + 1
        income = next_income if offset == 3 else city_economy.monthly_income(game, city.id, state, date=date)
        harvest = income['grain']
        factor = winter_agriculture.planning_multiplier(state, region, date) if region is not None else 100
        loss = harvest - harvest * min(100, factor) // 100
        if offset == 3:
            harvest += domestic.earned_grain(state, city.id, income)
            if state.month == facilities.HARVEST_MONTH:
                harvest += facilities.harvest_bonus(game, state, city) or 0
        reserves += income['reserves']
        garrison = city_economy.garrison_grain_cost(game.catalog.data, city.id, *date, row['active'], reserves)
        yield harvest, row['residents'] + garrison, loss


def _forecast(game, state, city, row, inbound, booked, turns, next_income, wharf_receipts=None):
    months = _forecast_months(game, state, city, row, turns, next_income)
    rations = row['residents'] + row['garrison']
    timeline, receipts, climate_losses = [], {}, {}
    installment_at_open = (state.day - 1) // 10
    daily_reserve, running = 0, 0
    for ahead in range(1, turns + 1):
        installment = (installment_at_open + ahead - 1) % 3 + 1
        harvest = wages = 0
        if installment == 3:
            harvest, rations, climate_loss = next(months)
            if climate_loss:
                climate_losses[ahead] = climate_loss
            wages = row['wage_grain']
        due = city_economy.turn_rations(rations, installment) + wages
        receipt = inbound.get(ahead, 0)
        receipts[ahead] = receipt
        timeline.append((harvest, due, receipt))
        # A donor cannot depend on another convoy to restore what it ships.
        running += due - harvest
        daily_reserve = max(daily_reserve, running)
    stock = max(0, city.grain - booked)
    gaps, balances, settled = balance(stock, timeline, before_meals=wharf_receipts)
    zero = (0 if not city.grain and row['fixed'] else
            next((ahead for ahead, amount in gaps if amount), None))
    due_now = gaps[0][1] if gaps else 0
    safety = row['safety_reserve']
    tail = max(0, safety - balances[-1]) if balances else 0
    # Cargo that will arrive beyond the horizon can fill long-term storage,
    # but cannot hide a gap/payroll charge before its actual arrival.
    tail = max(0, tail - sum(amount for ago, amount in inbound.items() if ago > turns))
    forecast = Forecast(row['fixed'], zero, gaps, daily_reserve, tail, settled,
                        receipts, tuple(timeline), max(0, logistics.LIMIT - stock), due_now)
    if wharf_receipts:
        forecast.wharf_receipts = wharf_receipts
    if climate_losses:
        weaker = [(income-climate_losses.get(ahead, 0), due, inbound)
                  for ahead, (income, due, inbound) in enumerate(timeline, 1)]
        adverse, _, _ = balance(stock, weaker, before_meals=wharf_receipts)
        additional = [(when, loss - normal) for (when, loss), (_, normal) in zip(adverse, gaps) if loss > normal]
        if additional and row['fixed']:
            deadline = additional[0][0]
            needed = min(row['fixed'], sum(loss for _, loss in additional))
            forecast.agricultural_risk = deadline, needed
    return forecast


def _monthly_schedule(game, state, city, row, turns, next_income, cache):
    # Cash, in-transit cargo and booked grain affect the daily balance, but do
    # not affect the month's production or the cost of feeding these troops.
    from . import winter_agriculture, winter_climate
    development = state.extension.get('city_development', {}).get('cities', {}).get(city.id)
    if cache is None or development is None:
        return list(_forecast_months(game, state, city, row, turns, next_income))
    opening = (state.day - 1) // 10
    period = state.year, state.month, opening, turns
    climate = winter_climate.enabled(state)
    planning = winter_agriculture.planning_enabled(state)
    region = winter_agriculture.region_for(game, city.id) if climate or planning else None
    dates_key = ('dates', period)
    if dates_key not in cache:
        dates = [divmod(state.year * 12 + state.month - 1 + offset // 3, 12)
                 for offset in range(3, opening + turns + 1, 3)]
        cache[dates_key] = tuple((year, month + 1) for year, month in dates)
    weather = tuple((winter_agriculture.multiplier(state, region, date) if climate else 100,
                     winter_agriculture.planning_multiplier(state, region, date) if planning else 100)
                    for date in cache[dates_key])
    bonus = domestic.earned_grain(state, city.id, next_income)
    harvest = facilities.harvest_bonus(game, state, city) if state.month == facilities.HARVEST_MONTH else None
    basis = (period, city_economy.production_basis(game, state, city.id, development),
             next_income['grain'], next_income['reserves'], bonus, harvest, weather,
             city.reserves, row['active'], row['residents'])
    previous = cache.get(city.id)
    if previous is None or previous[0] != basis:
        previous = cache[city.id] = basis, list(_forecast_months(game, state, city, row, turns, next_income))
    return previous[1]


def _rebase_forecast(cached, signature, inbound, docks):
    """Replay the cash-flow balance over a verified unchanged meal/harvest schedule."""
    old, prior = cached
    turns, grain, held, fixed, safety, rations, wages, months, _, _ = signature
    if (turns != old[0] or (rations, wages, months) != old[5:8]
            or any(loss for _, _, loss in months) or grain > logistics.LIMIT):
        return None
    receipts = {ahead: inbound.get(ahead, 0) for ahead in range(1, turns + 1)}
    timeline = tuple((harvest, due, receipts[ahead])
                     for ahead, (harvest, due, _) in enumerate(prior.timeline, 1))
    stock = max(0, grain - held)
    gaps, balances, settled = balance(stock, timeline, before_meals=docks)
    zero = (0 if not grain and fixed else next((day for day, gap in gaps if gap), None))
    late = sum(amount for day, amount in inbound.items() if day > turns)
    tail = max(0, safety - balances[-1] - late) if balances else 0
    return Forecast(fixed, zero, gaps, prior.reserve, tail, settled, receipts, timeline,
                    logistics.LIMIT-stock, gaps[0][1] if gaps else 0, wharf_receipts=dict(docks))


def _forecast_batch(game, state, jobs, turns, *, rebase=False):
    """Quote only memo misses, in caller order, with a single native or WASM request."""
    if not jobs:
        return {}
    if not ai_core.enabled():
        return {key: _forecast(game, state, state.cities[key], row, inbound, held, turns, income, docks)
                for key, (row, inbound, held, income, docks) in jobs.items()}

    days = range(1, turns + 1)
    opening = (state.day - 1) // 10
    phase = getattr(game, '_ai_routes', None)
    # Keep only the latest numeric request per city in this AI phase. Rebuild
    # inputs after every action, including receipt timing and monthly climate.
    cache = {}
    if phase is not None and phase[0] is game.catalog.data:
        cache = phase[1].setdefault(('city_grain_forecasts', opening, logistics.LIMIT), {})
    schedule = (phase[1].setdefault('monthly_schedules', {})
                if phase is not None and phase[0] is game.catalog.data else None)
    misses, forecasts, signatures = {}, {}, {}
    for key, (row, inbound, held, income, docks) in jobs.items():
        city = state.cities[key]
        docks = docks or {}
        months = _monthly_schedule(game, state, city, row, turns, income, schedule)
        rations = row['residents'] + row['garrison']
        signature = (turns, city.grain, held, row['fixed'], row['safety_reserve'], rations,
                     row['wage_grain'], months, tuple(inbound.items()), tuple(docks.items()))
        cached = cache.get(key)
        if cached is not None and signature == cached[0]:
            prior = cached[1]
            forecasts[key] = replace(prior, gaps=prior.gaps.copy(), balances=prior.balances.copy(),
                receipts=prior.receipts.copy(), risky_receipts={}, conditional_receipts={}, convoy_receipts=[],
                wharf_receipts=docks.copy())
        elif rebase and cached is not None and (result := _rebase_forecast(cached, signature, inbound, docks)) is not None:
            forecasts[key] = result
            cache[key] = signature, replace(result, gaps=result.gaps.copy(), balances=result.balances.copy(),
                                            receipts=result.receipts.copy(), wharf_receipts=docks.copy())
        else:
            signatures[key] = signature
            misses[key] = dict(grain=city.grain, booked=held, fixed=row['fixed'], safety=row['safety_reserve'],
                               rations=rations, wages=row['wage_grain'], months=months,
                               late=sum(amount for eta, amount in inbound.items() if eta > turns),
                               receipts=[(inbound.get(day, 0), docks.get(day, 0)) for day in days])
    quotes = ()
    if misses:
        quotes = ai_core.invoke('city_grain_forecasts', opening=opening, limit=logistics.LIMIT,
                                cities=list(misses.values()))
    for (key, inputs), quote in zip(misses.items(), quotes, strict=True):
        row, inbound, _, _, docks = jobs[key]
        zero, reserve, tail, room, risk, steps = quote
        gaps, balances, timeline = [], [], []
        receipts = {}
        for day, (harvest, due, missing, settled) in zip(days, steps, strict=True):
            gaps.append((day, missing))
            balances.append(settled)
            receipts[day] = inbound.get(day, 0)
            timeline.append((harvest, due, receipts[day]))
        forecasts[key] = Forecast(row['fixed'], zero, gaps, reserve, tail, balances, receipts,
                                  tuple(timeline), room, gaps[0][1] if gaps else 0,
                                  agricultural_risk=tuple(risk) if risk else None, wharf_receipts=docks or {})
        if phase is not None:
            built = forecasts[key]
            cache[key] = signatures[key], replace(built, gaps=built.gaps.copy(), balances=built.balances.copy(),
                                         receipts=built.receipts.copy())
    return forecasts


def sustainable(regular, civilians, wages, reserves, active_rate, reserve_rate, *, added=0):
    """Integer version of floor((income - civil costs - r*R) / a)."""
    return max(0, ((regular + added - civilians - wages) * 100 - reserves * reserve_rate) // active_rate)


def capacity(game, state, city, row):
    frontier = city_economy.frontier_outpost_at(game.catalog.data, city.id, state.year, state.month)
    active_rate, reserve_rate = (30, 30) if frontier else (18, 9)
    base = sustainable(row['regular'], row['residents'], row['wage_grain'], city.reserves,
                       active_rate, reserve_rate)
    # A spot-market quote or an individual convoy is finite. There is no
    # verified standing monthly supply contract in the current engine.
    combined = base
    wartime = sustainable(row['regular'], row['residents'], row['wage_grain'], city.reserves,
                          active_rate, reserve_rate, added=max(0, city.grain - row['minimum_reserve']))
    # Reassigning a reserve changes its existing maintenance rate rather than
    # adding a second soldier. At an outpost the two rates are identical.
    spare = (row['regular'] - row['residents'] - row['wage_grain']) * 100
    spare -= city.reserves * reserve_rate + row['active'] * active_rate
    fill = max(0, spare // (active_rate - reserve_rate)) if active_rate > reserve_rate else city.reserves
    return dict(sustainable_local=base, sustainable_combined=combined, sustainable_wartime=wartime,
                excess_troops=max(0, row['active'] - combined), sustainable_allocation=fill,
                active_rate=active_rate, reserve_rate=reserve_rate)


@dataclass
class FactionEconomyPlan:
    owner: str
    budgets: dict
    cities: dict
    commitments: Commitments
    active_away: int

    def shortages(self, state, *, within=3):
        keys = (key for key, forecast in self.cities.items()
                if forecast.monthly and forecast.zero_in is not None and forecast.zero_in <= within)
        return sorted(keys, key=lambda key: (self.cities[key].zero_in,
            -self.cities[key].first_missing, -sum(gap for t, gap in self.cities[key].gaps if t <= 3),
            not self.budgets[key]['threatened'], key))

    def agricultural_needs(self):
        return sorted(((key, *forecast.agricultural_risk) for key, forecast in self.cities.items()
                       if forecast.agricultural_risk and forecast.agricultural_risk[0] > 1),
                      key=lambda item: (item[1], -item[2], item[0]))

    def outlook(self, state):
        stock = sum(row['stock'] for row in self.budgets.values())
        runway = 0 if self.budgets and not stock else next((ahead for ahead, total in enumerate(
            map(sum, zip(*(row.balances for row in self.cities.values()))), 1) if total <= 0), None)
        return runway, {key: self.cities[key] for key in self.shortages(state, within=HORIZON)}

    def summary(self, state):
        rows = list(self.budgets.values())
        return dict(grain=sum(row['stock'] for row in rows), gold=sum(row['gold'] for row in rows),
                    regular=sum(row['regular'] for row in rows), fixed=sum(row['fixed'] for row in rows),
                    net=sum(row['net'] for row in rows), stationed=sum(row['active'] for row in rows),
                    deployed=self.active_away, reserves=sum(row['reserves'] for row in rows),
                    needs=self.shortages(state), donors=[k for k, row in self.budgets.items() if row['exportable']],
                    granaries=[k for k, row in self.budgets.items() if row['months'] == 12],
                    exportable=sum(row['exportable'] for row in rows), inbound=sum(row['inbound'] for row in rows),
                    timely=sum(row['timely_grain'] for row in rows),
                    committed=sum(row['march_grain'] + row['reserved_grain'] for row in rows))


def plan(game, state, owner, *, stationed=None, incomes=None, base=None, turns=HORIZON,
         granary=False, except_order=None, coordinated=False, forecast_memo=None, budget_memo=None, roster_memo=None,
         economy_memo=None):
    # The scheduler owns the memo for a single AI phase. Its commands do not
    # advance the calendar or change development, facilities, weather or owners.
    # Rebuild wallet, garrison and commitment inputs after every resource debit.
    projected_convoys = {} if granary else None
    budgets = (military_budget.budgets(game,state,owner,stationed=stationed,incomes=incomes,
                                      inbound_cache=projected_convoys, memo=budget_memo, roster_memo=roster_memo) if base is None else base)
    if not budgets:
        return FactionEconomyPlan(owner, {}, {}, Commitments(), 0)
    from . import strategic_granary, winter_strategy
    candidate = granary and strategic_granary.candidate(state)
    winter_reserves=winter_strategy.planned_reserves(game,state,owner)
    shipments, due = defaultdict(lambda: defaultdict(int)), defaultdict(int)
    uncertain = defaultdict(lambda: defaultdict(int)) if granary or coordinated else None
    conditional, convoy_rows = defaultdict(lambda: defaultdict(int)), defaultdict(list)
    book = pending(state, owner, granary=granary, except_id=except_order)
    away = set()
    intermediate = set()
    if coordinated:
        from . import transshipment
        intermediate = {batch['convoy'] for plan in transshipment._plans(state).values()
                        for batch in plan['batches'] if batch['target'] != plan['target']}
    for row in state.extension.get('logistics', {}).get('convoys', ()):
        if row['owner'] == owner:
            away.update(row['officers'])
        if coordinated and (row['id'] in intermediate or 'convoy_relief' in row):
            continue
        if ((candidate or coordinated) and row['owner'] == owner and not row['delivery_done']
                and row['status'] != 'returning' and row['target_march'] is None
                and 'convoy_relief' not in row and row['target'] in budgets):
            from . import granary_demand
            projected = projected_convoys.get(row['id']) if projected_convoys is not None else None
            if projected is None:
                projected = logistics.planning_inbound(game,row,state)
            fact = granary_demand.inbound(game, state, row, projected)
            target, eta = row['target'], fact['eta']
            if fact['status'] == 'reliable':
                shipments[target][eta] += fact['net']
                due[target] += fact['net']
            else:
                uncertain[target][eta] += fact['net']
                if fact['status'] == 'seasonal':
                    conditional[target][fact['conditional_eta']] += fact['net']
            convoy_rows[target].append(fact)
            continue
        if (row['owner'] == owner and row['status'] == 'outbound' and not row['delivery_done']
                and row['target_march'] is None and row['target'] in budgets):
            journey = row['journeys'][-1]
            eta = max(1, journey['arrival_turn'] - state.turn)
            projected = projected_convoys.get(row['id']) if granary else None
            if projected is None:
                projected = logistics.planning_inbound(game,row,state)
            if granary:
                from . import winter_travel, winter_weather
                supply = journey['supply']
                if ('convoy_relief' in row or row['target'] != journey['target'] or
                        journey['supply']['retreat_requested'] or supply['waiting'] or
                        any(not historical_campaigns.transit_allowed(state,owner,state.cities[key].owner)
                            for key in journey['quote']['path'][1:]) or
                        winter_weather.movement(state) and
                        winter_travel.route_risk(game,state,journey['quote'],eta*10)):
                    uncertain[row['target']][eta] += projected or row['cargo']['grain']
                    continue
            shipments[row['target']][eta] += projected
            due[row['target']] += projected
    for march in state.extension.get('travel', {}).get('marches', ()):
        if march['owner'] == owner:
            away.update(march['officers'])
    away.update(ident for ident in city_economy.absent_troops(game, state)
                if state.officers[ident].faction_id == owner and state.officers[ident].alive)
    from . import transport_infrastructure as wharf
    wharf_inbound = (wharf.planned_receipts(game, state, owner, turns)
                     if (granary or coordinated) and state.extension.get(wharf.FIELD) == wharf.COORDINATED_VERSION else {})
    staged, held_grain = defaultdict(int), defaultdict(int)
    for item in book.held.values():
        if item.plan_id.startswith('march:'):
            staged[item.source_city_id] += item.amount
        if item.resource_type == 'grain':
            held_grain[item.source_city_id] += item.amount
    forecast = dict.fromkeys(budgets)
    updated = {}
    row_inputs = {}
    jobs, signatures, reused = {}, {}, {}
    next_date = (state.year + (state.month == 12), state.month % 12 + 1)
    for key, row in budgets.items():
        city = state.cities[key]
        if economy_memo is not None:
            # A single recovery phase fixes calendar, cultivation and rules. The
            # budget service rechecks wallets, payroll, military and market inputs.
            # Its stored base row is replaced on a miss or endpoint invalidation.
            base_row = budget_memo[key][1]
            flows = (turns, held_grain[key], bool(staged), staged.get(key), winter_reserves.get(key),
                     shipments[key], due[key], uncertain[key], conditional[key], convoy_rows[key],
                     wharf_inbound.get(key))
            prior = economy_memo.get(key)
            if prior is not None and prior[0] is base_row and prior[1] == flows:
                budgets[key], forecast[key] = prior[2].copy(), replace(prior[3])
                continue
            updated[key] = row
            row_inputs[key] = base_row, flows
        minimum = row['fixed']
        safety = minimum * (3 if row['front'] else 2)
        cached = forecast_memo.get(key) if forecast_memo is not None else None
        next_income = cached[0] if cached is not None else city_economy.monthly_income(
            game, key, state, date=next_date)
        natural = next_income['reserves']
        held = held_grain[key]
        if key in winter_reserves:
            premium=winter_reserves[key][1]
            row.update(target=row['target']+premium,winter_reserve_extra=premium)
        row.update(gold=city.gold, reserves=city.reserves, minimum_reserve=minimum,
                   safety_reserve=safety, reserved_grain=held, next_natural_reserves=natural)
        if staged:
            row['staging_grain'] = staged[key]
        docks = wharf_inbound.get(key)
        if forecast_memo is not None:
            inputs = (turns, city.grain, city.reserves, held, row['active'], row['residents'], row['garrison'],
                      row['wage_grain'], minimum, safety, tuple(sorted(shipments[key].items())),
                      tuple(sorted(docks.items())) if docks else ())
            if cached is not None and cached[1] == inputs:
                reused[key] = replace(cached[2])
                continue
            signatures[key] = inputs
        jobs[key] = row, shipments[key], held, next_income, docks
    fresh = _forecast_batch(game, state, jobs, turns, rebase=economy_memo is not None)
    for key, row in (updated if economy_memo is not None else budgets).items():
        city = state.cities[key]
        held, minimum, safety = held_grain[key], row['minimum_reserve'], row['safety_reserve']
        docks = wharf_inbound.get(key)
        if key in fresh and forecast_memo is not None:
            forecast_memo[key] = jobs[key][3], signatures[key], fresh[key]
            projected = replace(fresh[key])
        else:
            projected = fresh[key] if key in fresh else reused[key]
        if granary or coordinated:
            projected.risky_receipts = dict(uncertain[key])
        if candidate or coordinated:
            projected.conditional_receipts = dict(conditional[key])
            projected.convoy_receipts = convoy_rows[key]
        forecast[key] = projected
        reserve = max(minimum, projected.reserve)
        if projected.agricultural_risk:
            row['agricultural_risk'] = projected.agricultural_risk
            reserve += projected.agricultural_risk[1]
        first = projected.zero_in
        timely = sum(amount for eta, amount in shipments[key].items()
                     if (first is None and eta <= turns) or first is not None and eta < first)
        if docks:
            timely += sum(amount for ahead, amount in docks.items() if ahead <= (first or turns))
        row.update(current_shortfall=projected.first_missing, zero_in=first, inbound=due[key],
                   timely_grain=timely, minimum_export_floor=reserve,
                   above_minimum=max(0, city.grain-held-minimum),
                   above_safety=max(0, city.grain-held-safety),
                   above_strategy=max(0, city.grain-held-row['target']),
                   exportable=max(0, city.grain-held-reserve))
        row.update(capacity(game, state, city, row))
        if economy_memo is not None:
            economy_memo[key] = (*row_inputs[key], row.copy(), replace(projected))
    return FactionEconomyPlan(owner, budgets, forecast, book,
                             sum(state.officers[ident].troops for ident in away))


def allocation_limit(game, state, city, row):
    if row['threatened']:
        # Current support must still cover the next ration payment.
        spare = max(0, city.grain - row['reserved_grain'] - row['next_installment'])
        spread = (row['active_rate'] - row['reserve_rate']) or 1
        return max(row['sustainable_allocation'], spare * 100 // spread)
    return row['sustainable_allocation'] if row['zero_in'] is None or row['zero_in'] > 3 else 0


def recruitment_limit(state, city, budget, requested):
    if budget['threatened']:
        return requested
    reserve_target = domestic.appointments(state, city.owner)['policy']['reserve_target']
    unmet = reserve_target - city.reserves - budget['next_natural_reserves']
    return min(requested, max(0, unmet), max(0, budget['sustainable_combined']-budget['active']))

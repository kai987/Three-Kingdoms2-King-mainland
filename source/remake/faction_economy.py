"""Read-only budgets, dated city forecasts and command-local resource commitments."""
from collections import defaultdict
from dataclasses import dataclass, field

from . import agriculture, public_granary, staging_supply, strategic_granary
from . import ai_core, city_economy, domestic, facilities, historical_campaigns
from . import logistics, logistics_rules, logistics_strategy, military_budget, winter_agriculture, winter_climate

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
    coordinate = granary and strategic_granary.enabled(state, 'coordination')

    def hold(item, city):
        if coordinate:
            if item.amount > 0:
                book.held.setdefault(item.commitment_id, item)
        else:
            book.reserve(item, city.grain)

    for row in staging_supply.active(state, owner=owner):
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


@dataclass(slots=True)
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
    storage_limit: int = logistics.LIMIT

    def for_batch(self, docks):
        """Copy mutable balance results. Rebuild commitment details for this plan."""
        return Forecast(self.monthly, self.zero_in, self.gaps.copy(), self.reserve, self.late_gap,
                        self.balances.copy(), self.receipts.copy(), self.timeline, self.room,
                        self.first_missing, {}, {}, [], self.agricultural_risk,
                        docks.copy() if docks else {}, self.storage_limit)

    def for_plan(self):
        # Balance arrays are read-only inside one recovery phase. Per-plan
        # receipts are assigned on the copy after applying current commitments.
        return Forecast(self.monthly, self.zero_in, self.gaps, self.reserve, self.late_gap,
                        self.balances, self.receipts, self.timeline, self.room, self.first_missing,
                        self.risky_receipts, self.conditional_receipts, self.convoy_receipts,
                        self.agricultural_risk, self.wharf_receipts, self.storage_limit)


def balance(stock, timeline, deliveries=(), *, before_meals=None, limit=logistics.LIMIT):
    """Deliveries arrive after the ration installment at the same turn."""
    extra = {}
    for eta, amount in deliveries:
        extra[eta] = extra.get(eta, 0) + amount
    gaps, balances, settled = [], [], []
    for ahead, (harvest, due, inbound) in enumerate(timeline, 1):
        if before_meals and (landed := before_meals.get(ahead)):
            stock = public_granary.projected(stock, landed, limit)
        if harvest:
            stock = public_granary.projected(stock, harvest, limit)
        stock -= due
        gaps.append((ahead, -stock if stock < 0 else 0))
        if stock < 0:
            stock = 0
        settled.append(stock)
        if extra:
            inbound += extra.get(ahead, 0)
        if inbound:
            stock = public_granary.projected(stock, inbound, limit)
        balances.append(stock)
    return gaps, balances, settled


def _forecast_months(game, state, city, row, turns, next_income):
    """Dated income and ration rules are shared with actual city settlement."""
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


def _forecast(game, state, city, row, inbound, booked, turns, next_income, wharf_receipts=None, *,
              seats=None, months=None, limit=None):
    months = (_forecast_months(game, state, city, row, turns, next_income)
              if months is None else iter(months))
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
    if limit is None:
        limit = public_granary.capacity(game, state, city, seats)
    gaps, balances, settled = balance(stock, timeline, before_meals=wharf_receipts, limit=limit)
    zero = (0 if not city.grain and row['fixed'] else
            next((ahead for ahead, amount in gaps if amount), None))
    due_now = gaps[0][1] if gaps else 0
    safety = row['safety_reserve']
    tail = max(0, safety - balances[-1]) if balances else 0
    # Cargo that will arrive beyond the horizon can fill long-term storage,
    # but cannot hide a gap/payroll charge before its actual arrival.
    tail = max(0, tail - sum(amount for ago, amount in inbound.items() if ago > turns))
    forecast = Forecast(row['fixed'], zero, gaps, daily_reserve, tail, settled,
                        receipts, tuple(timeline), max(0, limit - stock), due_now, storage_limit=limit)
    if wharf_receipts:
        forecast.wharf_receipts = wharf_receipts
    if climate_losses:
        weaker = [(income-climate_losses.get(ahead, 0), due, inbound)
                  for ahead, (income, due, inbound) in enumerate(timeline, 1)]
        adverse, _, _ = balance(stock, weaker, before_meals=wharf_receipts, limit=limit)
        additional = [(when, loss - normal) for (when, loss), (_, normal) in zip(adverse, gaps) if loss > normal]
        if additional and row['fixed']:
            deadline = additional[0][0]
            needed = min(row['fixed'], sum(loss for _, loss in additional))
            forecast.agricultural_risk = deadline, needed
    return forecast


def _monthly_basis(game, state, city, row, turns, next_income, cache, regional):
    # Cash, in-transit cargo and booked grain affect the daily balance, but do
    # not affect the month's production or the cost of feeding these troops.
    development = state.extension.get('city_development', {}).get('cities', {}).get(city.id)
    if development is None:
        return None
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
    # A batch has one date range and cannot settle a new weather observation.
    # This table expires before the next batch, including at the same tick.
    if regional is not None and region in regional:
        weather = regional[region]
    else:
        weather = tuple((winter_agriculture.multiplier(state, region, date) if climate else 100,
                         winter_agriculture.planning_multiplier(state, region, date) if planning else 100)
                        for date in cache[dates_key])
        if regional is not None:
            regional[region] = weather
    bonus = domestic.earned_grain(state, city.id, next_income)
    harvest = facilities.harvest_bonus(game, state, city) if state.month == facilities.HARVEST_MONTH else None
    basis = (period, city_economy.production_basis(game, state, city.id, development),
             next_income['grain'], next_income['reserves'], bonus, harvest, weather,
             city.reserves, row['active'], row['residents'])
    return basis


def _monthly_schedule(game, state, city, row, turns, next_income, cache, *, regional=None):
    basis = _monthly_basis(game, state, city, row, turns, next_income, cache, regional) if cache is not None else None
    if basis is None:
        return list(_forecast_months(game, state, city, row, turns, next_income))
    previous = cache.get(city.id)
    if previous is None or previous[0] != basis:
        previous = cache[city.id] = basis, list(_forecast_months(game, state, city, row, turns, next_income))
    return previous[1]


@dataclass(slots=True)
class _ReportForecast:
    # For summary(), recovery and the city ledger only. Never cache this
    # projection in a planning phase or use it for a hypothetical order.
    monthly: int
    zero_in: int | None
    gaps: tuple
    reserve: int
    receipts: dict
    first_missing: int
    agricultural_risk: tuple | None


def _forecast_batch(game, state, jobs, turns, *, seats=None, allocations=None, report=False):
    """Quote only memo misses, in caller order, with a single native or WASM request."""
    if not jobs:
        return {}
    phase = None if report else getattr(game, '_ai_routes', None)
    schedule = (phase[1].setdefault('monthly_schedules', {})
                if phase is not None and phase[0] is game.catalog.data else None)
    regional = {}
    # Short plans for one city dominate the call count. Keep them local,
    # send multi-city projections to the same native and browser core.
    separate = public_granary.enabled(state)
    scalar = (separate and len(jobs) < 4) or not ai_core.enabled()
    if (separate or scalar) and seats is None:
        seats = public_granary.headquarters(game, state)
    if scalar and schedule is None:
        return {key: _forecast(game, state, state.cities[key], row, inbound, held, turns, income, docks,
                               seats=seats)
                for key, (row, inbound, held, income, docks) in jobs.items()}

    days = range(1, turns + 1)
    opening = (state.day - 1) // 10
    # Keep only the latest numeric request per city in this AI phase. Rebuild
    # inputs after every action, including receipt timing and monthly climate.
    cache = {}
    if phase is not None and phase[0] is game.catalog.data:
        cache = phase[1].setdefault(('city_grain_forecasts', opening, logistics.LIMIT), {})
    misses, forecasts, signatures = {}, {}, {}
    for key, (row, inbound, held, income, docks) in jobs.items():
        city = state.cities[key]
        docks = docks or {}
        months = _monthly_schedule(game, state, city, row, turns, income, schedule, regional=regional)
        rations = row['residents'] + row['garrison']
        limit = public_granary.capacity(game, state, city, seats) if separate or scalar else logistics.LIMIT
        signature = (turns, limit, city.grain, held, row['fixed'], row['safety_reserve'], rations,
                     row['wage_grain'], months, tuple(inbound.items()), tuple(docks.items()))
        cached = cache.get(key)
        if cached is not None and signature == cached[0]:
            prior = cached[1]
            forecasts[key] = prior.for_batch(docks)
        elif scalar:
            built = _forecast(game, state, city, row, inbound, held, turns, income, docks,
                              months=months, limit=limit)
            cache[key] = signature, built.for_batch(docks)
            forecasts[key] = built
        else:
            signatures[key] = signature
            misses[key] = dict(limit=limit, grain=city.grain, booked=held, fixed=row['fixed'], safety=row['safety_reserve'],
                               rations=rations, wages=row['wage_grain'], months=months)
            if allocations is not None and 0 <= turns <= 360:
                # No dense zero pairs or late/timely scans for ordinary cities.
                ledger = dict(turns=turns)
                if inbound:
                    ledger['inbound'] = list(inbound.items())
                if docks:
                    ledger['docks'] = list(docks.items())
                misses[key]['ledger'] = ledger
            else:
                misses[key].update(late=sum(amount for eta, amount in inbound.items() if eta > turns),
                                   receipts=[(inbound.get(day, 0), docks.get(day, 0)) for day in days])
            if allocations is not None:
                frontier = city_economy.frontier_outpost_at(game.catalog.data, key, state.year, state.month)
                misses[key]['policy'] = (row['regular'], row['residents'], city.reserves,
                                         row['active'], bool(frontier), row['target'])
    quotes = ()
    if misses:
        quotes = ai_core.invoke('city_grain_forecasts', opening=opening, limit=logistics.LIMIT,
                                cities=list(misses.values()), report=report)
    for (key, inputs), quote in zip(misses.items(), quotes, strict=True):
        row, inbound, _, _, docks = jobs[key]
        zero, reserve, tail, room, risk, steps, *policy = quote
        if allocations is not None:
            # Attach only to the current decision. The forecast memo deliberately
            # knows nothing about the strategic target or the present levy.
            timely = policy.pop() if 'ledger' in inputs else None
            (local, wartime, excess, fill, active_rate, reserve_rate, floor,
             above_minimum, above_safety, above_strategy, exportable), = policy
            allocations[key] = dict(
                minimum_export_floor=floor, above_minimum=above_minimum, above_safety=above_safety,
                above_strategy=above_strategy, exportable=exportable, sustainable_local=local,
                sustainable_combined=local, sustainable_wartime=wartime, excess_troops=excess,
                sustainable_allocation=fill, active_rate=active_rate, reserve_rate=reserve_rate)
            if timely is not None:
                allocations[key]['timely_grain'] = timely
        if report:
            receipts = {day: inbound[day] for day in sorted(inbound) if 0 < day <= turns}
            forecasts[key] = _ReportForecast(row['fixed'], zero, tuple(enumerate(steps, 1)), reserve,
                                             receipts, steps[0], tuple(risk) if risk else None)
            continue
        gaps, balances, timeline = [], [], []
        receipts = {}
        for day, (harvest, due, missing, settled) in zip(days, steps, strict=True):
            gaps.append((day, missing))
            balances.append(settled)
            receipts[day] = inbound.get(day, 0)
            timeline.append((harvest, due, receipts[day]))
        forecasts[key] = Forecast(row['fixed'], zero, gaps, reserve, tail, balances, receipts,
                                  tuple(timeline), room, gaps[0][1] if gaps else 0,
                                  agricultural_risk=tuple(risk) if risk else None, wharf_receipts=docks or {},
                                  storage_limit=inputs['limit'])
        if phase is not None:
            built = forecasts[key]
            cache[key] = signatures[key], built.for_batch(built.wharf_receipts)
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


def discard_prices(game):
    # A failed compound dispatch may already have settled a purchase.
    phase = getattr(game, '_ai_routes', None)
    if phase is not None:
        phase[1].pop('priced_city_rows', None)


class _PlanInputs:
    """Extra dependencies when sharing priced city rows between AI decisions.

    Each read computes its own regional factors. The previous price and
    forecast per city live only inside Campaign._strategy_routes. The roster,
    threats, wallet, active freight and troop bills are checked by budgets().
    """

    def __init__(self, game, state, owner, turns):
        from . import grain_market, grain_units, market_pricing
        self.game, self.state = game, state
        self.prices, self.plans = game._ai_routes[1].setdefault('priced_city_rows', ({}, {}))
        self.absent = agriculture.absent_for_duty(game, state)
        # City, roster and active troop totals share this read with farm
        # rotation. Discard before any order, battle or roster change.
        self.garrisons = agriculture.batch_cache(game, state).setdefault('duty_garrisons', {})
        # A new plan always sees orders placed since the previous read.
        self.convoys = []
        self.away = set()
        self.development = state.extension['city_development']['cities']
        self.domestic = state.extension['domestic']['cities']
        self.markets = state.extension.get(grain_market.FIELD, {})
        self.snapshots = market_pricing.pool(state)['snapshots'] if market_pricing.stage(state) else {}
        self.period = (owner, state.turn, state.year, state.month, state.day, turns,
                       facilities._ready(state, owner), grain_units.denominator())
        opening = (state.day - 1) // 10
        self.dates = [(state.year, state.month)]
        for offset in range(3, opening+turns+1, 3):
            year, month = divmod(state.year*12+state.month-1+offset//3, 12)
            self.dates.append((year, month+1))
        self.climate = winter_climate.enabled(state)
        self.planning = winter_agriculture.planning_enabled(state)
        self.regions = {}

    def basis(self, city):
        game, state, key = self.game, self.state, city.id
        weather = ()
        if self.climate or self.planning:
            region = winter_agriculture.region_for(game, key)
            if region not in self.regions:
                self.regions[region] = tuple((
                    winter_agriculture.multiplier(state, region, date) if self.climate else 100,
                    winter_agriculture.planning_multiplier(state, region, date) if self.planning else 100
                ) for date in self.dates)
            weather = self.regions[region]
        office = self.domestic[key]
        units = domestic._earned_income_units(office) if office['income_month'] == domestic._month(state) else 0
        market = self.markets.get(key)
        return (self.period, city_economy.production_basis(game, state, key, self.development[key]),
                units, weather,
                facilities.harvest_bonus(game, state, city) if state.month == facilities.HARVEST_MONTH else None,
                market['stock'] if market else None, tuple(self.snapshots.get(key, ())))


@agriculture.duty_scope
@city_economy.production_quote
def plan(game, state, owner, *, stationed=None, incomes=None, base=None, turns=HORIZON,
         granary=False, except_order=None, coordinated=False, forecast_memo=None, budget_memo=None, roster_memo=None,
         economy_memo=None, report=None, _batch=None):
    # The scheduler owns its short-lived memo and discards changed endpoints.
    # Across schedulers, check the full production and price inputs again.
    # Never write caller-supplied estimates into the shared price book.
    dependencies = None
    phase = getattr(game, '_ai_routes', None)
    scheduler = economy_memo is not None and budget_memo is not None
    standalone = forecast_memo is not None and not scheduler
    if standalone:
        dates, regions = {}, {}
    direct = all(m is None for m in (forecast_memo, budget_memo, roster_memo, economy_memo))
    if (report is None and phase and phase[0] is game.catalog.data and state.phase == 'ai'
            and base is None and stationed is None and incomes is None and (scheduler or direct)
            and 'city_development' in state.extension and 'domestic' in state.extension):
        dependencies = _PlanInputs(game, state, owner, turns)
    projected_convoys = {} if granary or coordinated else None
    budgets = (military_budget.budgets(game,state,owner,stationed=stationed,incomes=incomes,
                                      inbound_cache=projected_convoys, memo=budget_memo, roster_memo=roster_memo,
                                      dependencies=dependencies, report=report) if base is None else base)
    if not budgets:
        empty = FactionEconomyPlan(owner, {}, {}, Commitments(), 0)
        return empty if _batch is None else lambda fresh, allocations: empty
    from . import strategic_granary, winter_strategy
    candidate = granary and strategic_granary.candidate(state)
    winter_reserves=winter_strategy.planned_reserves(game,state,owner)
    shipments, due = defaultdict(lambda: defaultdict(int)), defaultdict(int)
    if 'grain_delivery' in state.extension:
        from . import grain_delivery
        grain_delivery.forecast(game, state, owner, shipments, single_owner=dependencies is not None)
        for key, timeline in shipments.items():
            due[key] += sum(timeline.values())
    uncertain = defaultdict(lambda: defaultdict(int)) if granary or coordinated else None
    conditional, convoy_rows = defaultdict(lambda: defaultdict(int)), defaultdict(list)
    book = pending(state, owner, granary=granary, except_id=except_order)
    away = dependencies.away if dependencies is not None else set()
    intermediate = set()
    if coordinated:
        from . import transshipment
        intermediate = {batch['convoy'] for plan in transshipment._plans(state).values()
                        for batch in plan['batches'] if batch['target'] != plan['target']}
    convoys = (dependencies.convoys if dependencies is not None else
               state.extension.get('logistics', {}).get('convoys', ()))
    for row in convoys:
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
    if dependencies is None:
        for march in state.extension.get('travel', {}).get('marches', ()):
            if march['owner'] == owner:
                away.update(march['officers'])
    inputs = report if report is not None else dependencies
    absent = inputs.absent if inputs is not None else city_economy.absent_troops(game, state)
    away.update(ident for ident in absent if state.officers[ident].faction_id == owner and state.officers[ident].alive)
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
    caching = economy_memo is not None or dependencies is not None
    # A same-turn annex or headquarters transfer can invalidate a forecast
    # without changing stock, production, troops or any outstanding shipment.
    storage = public_granary.enabled(state)
    seats = report.seats if report is not None else None
    if storage and seats is None:
        seats = public_granary.owner_seat(game, state, owner)
    if caching:
        prices = budget_memo if budget_memo is not None else dependencies.prices
    for key, row in budgets.items():
        city = state.cities[key]
        capacity_key = (public_granary.capacity(game, state, city, seats)
                        if seats is not None and (caching or standalone) else None)
        if caching:
            # Incoming risk reports are always taken from the live ledger.
            # Only firm, dated receipts enter the balance calculation.
            base_row = prices[key][1]
            incoming = shipments.get(key)
            docks = wharf_inbound.get(key)
            flows = (turns, held_grain.get(key, 0), staged.get(key, 0) if staged else None,
                     winter_reserves.get(key), tuple(incoming.items()) if incoming else (),
                     due.get(key, 0), tuple(docks.items()) if docks else (), capacity_key)
            prior = economy_memo.get(key) if economy_memo is not None else None
            if prior is None and dependencies is not None:
                prior = dependencies.plans.get(key)
            if prior is not None and prior[0] is base_row and prior[1] == flows:
                budgets[key] = prior[2].copy()
                forecast[key] = prior[3].for_batch(docks)
                if economy_memo is not None:
                    economy_memo[key] = prior
                continue
            # Budgets built with _PlanInputs are base prices. Make just
            # one working copy, and only for rows that need enrichment.
            if row is base_row:
                budgets[key] = row = base_row.copy()
            updated[key] = row
            row_inputs[key] = base_row, flows
        minimum = row['fixed']
        safety = minimum * (3 if row['front'] else 2)
        cached = forecast_memo.get(key) if forecast_memo is not None else None
        # A caller may reuse only the forecast memo across two independent
        # reads. Recheck dated income and the rest of the production schedule.
        next_income = cached[0] if cached is not None and not standalone else city_economy.monthly_income(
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
            production = None
            if standalone:
                production = _monthly_basis(game, state, city, row, turns, next_income, dates, regions)
                if production is None:
                    cached = None
            inputs = (turns, production, city.grain, city.reserves, held, row['active'], row['residents'], row['garrison'],
                      row['wage_grain'], minimum, safety, tuple(sorted(shipments[key].items())),
                      tuple(sorted(docks.items())) if docks else (), capacity_key)
            if cached is not None and cached[1] == inputs:
                reused[key] = cached[2].for_batch(docks)
                continue
            signatures[key] = inputs
        jobs[key] = row, shipments[key], held, next_income, docks
    # Only the read-only campaign report can defer a quote. The closure
    # retains that realm's private commitments, flow ledger and budgets.
    def finish(fresh, allocations):
        for key, row in (updated if caching else budgets).items():
            city = state.cities[key]
            held, minimum, safety = held_grain[key], row['minimum_reserve'], row['safety_reserve']
            docks = wharf_inbound.get(key)
            if key in fresh and forecast_memo is not None:
                forecast_memo[key] = jobs[key][3], signatures[key], fresh[key]
                projected = fresh[key].for_batch(docks)
            else:
                projected = fresh[key] if key in fresh else reused[key]
            forecast[key] = projected
            reserve = max(minimum, projected.reserve)
            if projected.agricultural_risk:
                row['agricultural_risk'] = projected.agricultural_risk
                reserve += projected.agricultural_risk[1]
            first = projected.zero_in
            timely = allocations.get(key, {}).get('timely_grain')
            if timely is None:
                timely = sum(amount for eta, amount in shipments[key].items()
                             if (first is None and eta <= turns) or first is not None and eta < first)
                if docks:
                    timely += sum(amount for ahead, amount in docks.items() if ahead <= (first or turns))
            row.update(current_shortfall=projected.first_missing, zero_in=first, inbound=due[key],
                       timely_grain=timely)
            if key in allocations:
                row.update(allocations[key])
            else:
                row.update(minimum_export_floor=reserve, above_minimum=max(0, city.grain-held-minimum),
                           above_safety=max(0, city.grain-held-safety),
                           above_strategy=max(0, city.grain-held-row['target']),
                           exportable=max(0, city.grain-held-reserve))
                row.update(capacity(game, state, city, row))
            if caching:
                stored = (*row_inputs[key], row.copy(), projected.for_batch({}))
                if economy_memo is not None:
                    economy_memo[key] = stored
                if dependencies is not None:
                    dependencies.plans[key] = stored
        # Risk reports are descriptive, even when delivery amounts match.
        # Attach the fresh details after the numeric cache has taken its copy.
        if granary or coordinated:
            # Numeric forecasts start with private empty containers. All three
            # ledgers below are local to this plan. Only populate affected cities.
            for key, amounts in uncertain.items():
                forecast[key].risky_receipts = dict(amounts)
            if candidate or coordinated:
                for key, amounts in conditional.items():
                    forecast[key].conditional_receipts = dict(amounts)
                for key, facts in convoy_rows.items():
                    forecast[key].convoy_receipts = facts
        return FactionEconomyPlan(owner, budgets, forecast, book,
                                 sum(state.officers[ident].troops for ident in away))

    if _batch is not None:
        _batch.update(jobs)
        return finish
    allocations = {}
    if dependencies is not None:
        fresh = _forecast_batch(game, state, jobs, turns, seats=seats, allocations=allocations)
    else:
        fresh = _forecast_batch(game, state, jobs, turns, seats=seats) if storage else _forecast_batch(game, state, jobs, turns)
    return finish(fresh, allocations)


@agriculture.duty_scope
@city_economy.production_quote
def report_plans(game, state, batch, stationed, incomes):
    """One immutable report and one ordered forecast batch for all owners."""
    jobs, pending_plans, allocations = {}, {}, {}
    for owner in sorted(batch.holdings):
        pending_plans[owner] = plan(game, state, owner, stationed=stationed, incomes=incomes,
                                    report=batch, _batch=jobs)
    fresh = _forecast_batch(game, state, jobs, HORIZON, seats=batch.seats, allocations=allocations, report=True)
    return {owner: finish(fresh, allocations) for owner, finish in pending_plans.items()}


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

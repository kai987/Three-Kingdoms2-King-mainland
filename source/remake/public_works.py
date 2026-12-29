"""Local public works. Quotes are read-only, orders pre-fund one contract,
and the council commits at most one shift per town per ten-day period.
"""
from .works_catalog import BY_CITY, PLANS

FIELD = 'public_works'
GOODS = ('timber', 'iron', 'tools')


def enabled(game, state):
    return ('city_development' in state.extension
            and (game.catalog.data.get('main_scenario') or {}).get('group') != 'if')


def records(state):
    return state.extension.get('strategy_council', {}).get(FIELD, {})


def active(state, city):
    jobs = records(state)
    if jobs:
        for key in BY_CITY.get(city, ()):
            if key in jobs and jobs[key]['left']:
                return key
    return None


def benefit(state, city, effect):
    jobs = records(state)
    if not jobs:
        return 0
    return sum(PLANS[k].gain for k in BY_CITY.get(city, ())
               if k in jobs and not jobs[k]['left'] and PLANS[k].effect == effect)


def road_bonus(state, source, target, departure=None):
    """Use only existing Qinling land legs, in either direction."""
    jobs = records(state)
    if not jobs or 'hanzhong' not in (source, target):
        return 0
    branch = {'fufeng': 'baoxie', 'jingzhao': 'ziwu'}.get(target if source == 'hanzhong' else source)
    if not branch:
        return 0
    # The council completes jobs after departures. Old receipts must still
    # validate against the bottleneck in force when the cargo was loaded.
    turn = state.turn if departure is None else departure
    return sum(PLANS[k].gain for k in (branch, 'tangluo')
               if k in jobs and not jobs[k]['left'] and jobs[k]['finish'] < turn)


def quota(state, city, date=None):
    from . import canals, seismic_belts
    if state.cities[city].owner == 'neutral':
        return 0
    population = state.extension['city_development']['cities'][city]['population']
    channel = canals.workers(city, date or (state.year, state.month)) if seismic_belts.seasonal(state) else 0
    return max(0, population // 10 - channel)


def available(state, city, batch=None, date=None):
    from . import industry, workforce, agriculture
    p = industry.pool(state)
    capacity = quota(state, city, date)
    if p and p['stage'] >= 8:
        # Ignore this contract when measuring its own possible shift.
        labor = workforce.allocate(state, p, city, batch or workforce.index(state, p), include_works=False)
        return max(0, capacity - (labor['limit'] - labor['free']))
    farm = state.extension.get(agriculture.FIELD, {}).get('projects', {}).get(city)
    if farm and farm['owner'] == state.cities[city].owner:
        if farm['kind'] in agriculture.CIVIL:
            capacity -= 50 * agriculture.civil_teams(state, state.cities[city], farm['level'])
        elif farm['kind'] == 'water':
            capacity -= 50 * farm['level']
    return max(0, capacity)


def shift(state, city, key, capacity):
    return min(capacity, PLANS[key].crew, records(state)[key]['left'])


def workers(state, city, date=None):
    key = active(state, city)
    if not key:
        return 0
    capacity = available(state, city, date=date)
    hands = shift(state, city, key, capacity)
    if date:
        # A forecast holds staffing steady, but cannot keep a finished crew
        # in the fields' deductions through every future winter.
        turns = max(0, ((date[0]-state.year)*12 + date[1]-state.month)*3 - (state.day-1)//10)
        return min(hands, max(0, records(state)[key]['left'] - turns*hands))
    return hands


def budget(plan, used):
    from .industry import PRICE
    return plan.fee + sum((n - used.get(g, 0)) * PRICE[g] for g, n in plan.materials.items())


def supplies(state, home):
    from . import industry, fiscal, payroll, transport_capacity
    p = industry.pool(state)
    town = p['towns'].get(home.id) if p and p['stage'] >= 4 else None
    due = payroll.monthly_due(state, home)
    floors = (fiscal.floors(state, home, 100, 500, due=due) if fiscal.enabled(state)
              else (100 + due['gold'], 500 + due['grain']))
    committed = home.grain - transport_capacity.current_grain(state, home)
    return town, (floors[0], floors[1] + committed)


def gain(game, state, plan):
    from . import farmland
    row = state.extension['city_development']['cities'][plan.city]
    if plan.effect == 'land':
        limit = farmland.limit(game, plan.city) if 'cropland' in row else 999
        return max(0, min(plan.gain, limit - row['land']))
    if plan.effect in ('court', 'store'):
        return min(plan.gain, 100 - row['governance'])
    return plan.gain


def quote(game, state, home, key, capacity, supply):
    from . import industry, command_books
    plan = PLANS[key]
    town, (cash, grain) = supply
    used = {g: min(n, industry.stock(town, g)) for g, n in plan.materials.items()} if town else {}
    cost = budget(plan, used)
    benefit = gain(game, state, plan)
    blocks = []
    if active(state, home.id):
        blocks.append('busy')
    if not capacity:
        blocks.append('people')
    if not benefit and not (plan.effect == 'store' and 'public_granary' in state.extension):
        blocks.append('full')
    if home.gold < cost + cash:
        blocks.append('gold')
    if home.grain < plan.grain + grain:
        blocks.append('grain')
    if not command_books.can_spend(state, home.owner, 'strategy'):
        blocks.append('book')
    return dict(used=used, gold=cost, keepGold=cash, keepGrain=grain, blocks=blocks,
                gain=benefit, hands=min(capacity, plan.crew))


def view(game, state):
    if not enabled(game, state):
        return []
    from . import industry, workforce
    jobs = records(state)
    supplies_by_city = {}
    batch = None
    rows = []
    for key, plan in PLANS.items():
        city = plan.city
        home = state.cities.get(city)
        if not home:
            continue
        job = jobs.get(key)
        phase = ('active' if job['left'] else 'complete') if job else (
            'future' if (state.year, state.month) < plan.date else 'ready')
        row = dict(key=key, city=city, phase=phase, date=plan.date, title=plan.title,
                   source=plan.source, account=plan.account, crew=plan.crew, turns=3*plan.months,
                   materials=plan.materials, grain=plan.grain, fee=plan.fee, gold=budget(plan, {}),
                   effect=plan.effect, gain=plan.gain, left=plan.shifts)
        if job:
            row.update(job)
        if home.owner == state.player and phase in ('ready', 'active'):
            if city not in supplies_by_city:
                if not supplies_by_city:
                    batch = workforce.index(state, industry.pool(state))
                supplies_by_city[city] = available(state, city, batch), supplies(state, home)
            capacity, supply = supplies_by_city[city]
            if job:
                row['hands'] = shift(state, city, key, capacity)
            else:
                row.update(quote(game, state, home, key, capacity, supply))
        rows.append(row)
    return rows


def start(state, home, key, offer, town):
    from . import command_books, industry, strategy
    command_books.spend(state, home, 'strategy')
    plan = PLANS[key]
    home.gold -= offer['gold']
    home.grain -= plan.grain
    for good, count in offer['used'].items():
        if count:
            industry.consume(town, good, count)
    pool = state.extension.setdefault(strategy.KEY, strategy.new_pool())
    pool.setdefault(FIELD, {})[key] = dict(start=state.turn, left=plan.shifts,
        gold=offer['gold'], used=offer['used'], sponsor=home.owner)


def order(game, state, home, data):
    from .strategy import check, check_keys
    check_keys(data, 'project')
    key = data['project']
    check(enabled(game, state) and isinstance(key, str) and key in PLANS and key not in records(state))
    plan = PLANS[key]
    check(plan.city == home.id and plan.date <= (state.year, state.month))
    supply = supplies(state, home)
    offer = quote(game, state, home, key, available(state, home.id), supply)
    check(not offer['blocks'])
    start(state, home, key, offer, supply[0])


def commission(game, state, home, batch, gold_floor, grain_floor):
    """Use the existing monthly AI production slot, never commandeer player cities."""
    if (home.owner == state.player or home.id not in BY_CITY or not enabled(game, state)
            or active(state, home.id)):
        return False
    for key in BY_CITY[home.id]:
        plan = PLANS[key]
        if (key in records(state) or key in ('ziwu', 'tangluo')
                or not 0 <= (state.year-plan.date[0])*12 + state.month-plan.date[1] < 24):
            continue
        supply = supplies(state, home)
        offer = quote(game, state, home, key, available(state, home.id, batch), supply)
        if (not offer['blocks'] and offer['hands'] == plan.crew and offer['gold'] <= home.gold//4
                and plan.grain <= home.grain//4 and home.gold-offer['gold'] >= gold_floor
                and home.grain-plan.grain >= grain_floor):
            start(state, home, key, offer, supply[0])
            return True
    return False


def shifts(state, pool):
    from . import workforce, industry
    running = [(k, PLANS[k].city) for k, job in pool.get(FIELD, {}).items() if job['left']]
    if not running:
        return {}
    batch = workforce.index(state, industry.pool(state))
    return {k: shift(state, city, k, available(state, city, batch)) for k, city in running}


def advance(game, state, pool, assignments):
    from . import strategy
    for key, hands in assignments.items():
        job = pool[FIELD][key]
        job['left'] -= hands
        if job['left']:
            continue
        plan = PLANS[key]
        row = state.extension['city_development']['cities'][plan.city]
        actual = gain(game, state, plan)
        if plan.effect == 'land':
            row['land'] += actual
        elif plan.effect in ('court', 'store'):
            row['governance'] += actual
        job.update(finish=state.turn, gain=actual)
        strategy.report(state, pool, state.cities[plan.city].owner, plan.city, 'public_complete', actual)


def validate(game, state, pool, valid):
    jobs = pool.get(FIELD, {})
    valid(type(jobs) is dict and jobs.keys() <= PLANS.keys() and (not jobs or enabled(game, state)))
    from .historical_campaigns import _turn_date
    periods = {}
    for key, job in jobs.items():
        plan = PLANS[key]
        valid(plan.city in state.cities and type(job) is dict and type(job.get('left')) is int)
        running = job['left'] != 0
        fields = {'start', 'left', 'gold', 'used', 'sponsor'}
        valid(set(job) == (fields if running else fields | {'finish', 'gain'}))
        valid(type(job['start']) is int and 1 <= job['start'] <= state.turn and
              isinstance(job['sponsor'], str) and job['sponsor'] in game.catalog.factions
              and job['sponsor'] != 'neutral' and 0 <= job['left'] <= plan.shifts)
        valid(_turn_date(game.catalog, job['start']) >= plan.date)
        used = job['used']
        valid(type(used) is dict and (not used or set(used) == set(GOODS)) and
              all(type(n) is int and 0 <= n <= plan.materials[g] for g, n in used.items()))
        valid(type(job['gold']) is int and job['gold'] == budget(plan, used))
        if running:
            valid(plan.shifts-job['left'] <= plan.crew * max(0, pool['settled'] - job['start'] + 1))
        else:
            valid(type(job['finish']) is int and job['start'] + 3*plan.months - 1 <= job['finish']
                  <= pool['settled'] and type(job['gain']) is int and 0 <= job['gain'] <= plan.gain
                  and (plan.effect in ('land', 'court', 'store') or job['gain'] == plan.gain))
        periods.setdefault(plan.city, []).append((job['start'], job.get('finish', state.turn)))
    for windows in periods.values():
        windows.sort()
        valid(all(a[1] < b[0] for a, b in zip(windows, windows[1:])))

"""Local public works. Quotes are read-only, orders pre-fund one contract,
and the council commits at most one shift per town per ten-day period.
"""
from . import irrigation
from .works_catalog import BY_CITY, CATCHMENTS, OPTIONS, PLANS, RIVERS, ROADS, WATER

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


def crop_bonus(state, city):
    return irrigation.bonus(state, city, 'crop')


def protections(state, turn):
    """One snapshot for a weather step. Apply the dated local and partial shares."""
    result = {}
    for key, job in records(state).items():
        if key not in WATER or job['left'] or job.get('water_since', turn+1) > turn:
            continue
        for city in CATCHMENTS[key]:
            if city not in state.cities:
                continue
            if city != PLANS[key].city and job.get('irrigation_since', turn+1) > turn:
                continue
            risk = result.setdefault(city, dict(flood=0, drought=0))
            for kind in risk:
                risk[kind] = min(60, risk[kind] + irrigation.percent(key, job, city, kind, turn))
    return result


def _capacity_bonus(state, keys, departure):
    # An in-flight convoy keeps the limit at its own date of dispatch.
    jobs = records(state)
    turn = state.turn if departure is None else departure
    return sum(((5*(4-irrigation.level(jobs[k], turn))+2)//4 if k in WATER else PLANS[k].gain) for k in keys
               if k in jobs and not jobs[k]['left'] and jobs[k]['finish'] < turn)


def river_bonus(state, route, departure=None):
    return _capacity_bonus(state, RIVERS.get(route, ()), departure)


def road_bonus(state, source, target, departure=None, *, route=None):
    if route == 'hanzhong:jingzhao:tangluo':
        return _capacity_bonus(state, ('tangluo',), departure)
    pair = (source, target) if source < target else (target, source)
    keys = ROADS.get(pair, ())
    if 'road_posts' not in state.extension.get('strategy_council', {}) and ('baoxie' in keys or 'ziwu' in keys):
        keys = (*keys,'tangluo')  # Replay the pre-survey rules of old saves.
    return _capacity_bonus(state, keys, departure)


def salvage(game, state, home):
    """A one-off credit against contracted new timber, never inventory to sell."""
    from . import route_network
    path = ('wuchang', 'qichun', 'lujiang', 'danyang')
    if any(c not in state.cities or state.cities[c].owner != home.owner for c in path):
        return 0
    needed = set(zip(path, path[1:]))
    for leg in route_network.usable(game, state, home.owner):
        if leg['mode'] == 'river':
            needed.discard((leg['from'], leg['to']))
        if not needed:
            return 10
    return 0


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


def extra_due(state, city):
    if irrigation.pending(state, city):
        return True
    jobs = records(state)
    return any('care' in jobs[k] and ('repair' in jobs[k] or irrigation.due(jobs[k]) == state.turn)
               for k in BY_CITY.get(city, ()) if k in jobs)


def workers(state, city, date=None):
    key = active(state, city)
    extra = extra_due(state, city)
    if not key and not extra:
        return 0
    capacity = available(state, city, date=date)
    hands = shift(state, city, key, capacity) if key else 0
    turns = 0
    if date:
        turns = max(0, ((date[0]-state.year)*12 + date[1]-state.month)*3 - (state.day-1)//10)
        if key:
            hands = min(hands, max(0, records(state)[key]['left'] - turns*hands))
    if not turns and extra:
        hands += sum(irrigation.assigned(state, city, capacity, building=hands).values())
    return hands


def budget(plan, used, reused=0):
    from .industry import PRICE
    return plan.fee + sum((n - used.get(g, 0) - (reused if g == 'timber' else 0)) * PRICE[g]
                          for g, n in plan.materials.items())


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
    reused = salvage(game, state, home) if key == 'taichu' else 0
    needs = plan.materials
    needs['timber'] -= reused
    used = {g: min(n, industry.stock(town, g)) for g, n in needs.items()} if town else {}
    cost = budget(plan, used, reused)
    benefit = gain(game, state, plan)
    blocks = []
    if active(state, home.id):
        blocks.append('busy')
    if not capacity:
        blocks.append('people')
    if not benefit and key not in WATER and not (plan.effect == 'store' and 'public_granary' in state.extension):
        blocks.append('full')
    if home.gold < cost + cash:
        blocks.append('gold')
    if home.grain < plan.grain + grain:
        blocks.append('grain')
    if not command_books.can_spend(state, home.owner, 'strategy'):
        blocks.append('book')
    return dict(used=used, reused=reused, gold=cost, keepGold=cash, keepGrain=grain, blocks=blocks,
                gain=benefit, hands=min(capacity, plan.crew))


def effect_details(key):
    """Share the immutable part of a work's description with event replays."""
    plan = PLANS[key]
    details = dict(effect=plan.effect)
    if key in OPTIONS:
        details['optional'] = True
    if plan.effect == 'store':
        details['storage'] = plan.gain
    if key in WATER:
        details['water'] = WATER[key]._asdict()
    return details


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
                   gain=plan.gain, left=plan.shifts)
        row.update(effect_details(key))
        if job:
            row.update({k: v for k, v in job.items() if k not in ('care', 'repair')})
        capacity = supply = None
        local = home.owner == state.player
        if local and (phase in ('ready', 'active') or (key in WATER and phase == 'complete')):
            if city not in supplies_by_city:
                if batch is None:
                    batch = workforce.index(state, industry.pool(state))
                supplies_by_city[city] = available(state, city, batch), supplies(state, home)
            capacity, supply = supplies_by_city[city]
        if key in WATER:
            row['irrigation'] = irrigation.details(state, key, job, capacity, supply)
        if local and phase in ('ready', 'active'):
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
    if offer.get('reused'):
        pool[FIELD][key]['reused'] = offer['reused']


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
    supply = capacity = None
    for key in BY_CITY[home.id]:
        plan = PLANS[key]
        if (key in records(state) or key in OPTIONS
                or not 0 <= (state.year-plan.date[0])*12 + state.month-plan.date[1] < 24):
            continue
        if supply is None:
            supply = supplies(state, home)
            capacity = available(state, home.id, batch)
        offer = quote(game, state, home, key, capacity, supply)
        if (not offer['blocks'] and offer['hands'] == plan.crew and offer['gold'] <= home.gold//4
                and plan.grain <= home.grain//4 and home.gold-offer['gold'] >= gold_floor
                and home.grain-plan.grain >= grain_floor):
            start(state, home, key, offer, supply[0])
            return True
    return False


def shifts(state, pool):
    from . import workforce, industry
    jobs = pool.get(FIELD, {})
    running = {PLANS[k].city: k for k, job in jobs.items() if job['left']}
    cities = dict.fromkeys(running)
    for k, job in jobs.items():
        if 'care' in job and ('repair' in job or irrigation.due(job) == state.turn):
            cities[PLANS[k].city] = None
    cities.update(pool.get(irrigation.PENDING, {}))
    building, extra = {}, {}
    if cities:
        batch = workforce.index(state, industry.pool(state))
        for city in sorted(cities):
            capacity = available(state, city, batch)
            key = running.get(city)
            if key:
                building[key] = shift(state, city, key, capacity)
            extra[city] = irrigation.assigned(state, city, capacity, building=building.get(key, 0))
    return building, extra


def advance(game, state, pool, assignments):
    from . import strategy, observer
    assignments, extra = assignments
    irrigation.settle(state, pool, extra)
    # Legacy completed works lack a dated weather receipt. Do not change
    # the weather already experienced or replayed from a pre-upgrade save.
    for key, job in pool.get(FIELD, {}).items():
        if key in WATER and not job['left']:
            if 'water_since' not in job:
                job['water_since'] = state.turn + 1
            if 'irrigation_since' not in job or job['water_since'] > job['irrigation_since']:
                job.update(irrigation_since=state.turn+1, care=[])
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
        if key in WATER:
            job.update(water_since=state.turn+1, irrigation_since=state.turn+1, care=[])
        owner = state.cities[plan.city].owner
        strategy.report(state, pool, owner, plan.city, 'public_complete', actual)
        if owner == state.player or state.player == observer.SEAT:
            game._emit_event(state, 'work_completed', city_ids=[plan.city], factions=[owner],
                             audience='world', details=dict(project=key, gain=actual))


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
        if 'water_since' in job:
            valid(key in WATER and not running and type(job.get('finish')) is int
                  and type(job['water_since']) is int and job['finish'] < job['water_since'] <= pool['settled']+1)
            fields.add('water_since')
        if {'care', 'irrigation_since', 'repair'} & job.keys():
            irrigation.validate(job, key, pool['settled'], valid)
            fields.update(('care', 'irrigation_since'))
            if 'repair' in job:
                fields.add('repair')
        if 'reused' in job:
            valid(key == 'taichu' and type(job['reused']) is int and job['reused'] == 10)
            fields.add('reused')
        valid(set(job) == (fields if running else fields | {'finish', 'gain'}))
        valid(type(job['start']) is int and 1 <= job['start'] <= state.turn and
              isinstance(job['sponsor'], str) and job['sponsor'] in game.catalog.factions
              and job['sponsor'] != 'neutral' and 0 <= job['left'] <= plan.shifts)
        valid(_turn_date(game.catalog, job['start']) >= plan.date)
        used = job['used']
        valid(type(used) is dict and (not used or set(used) == set(GOODS)) and
              all(type(n) is int and 0 <= n <= plan.materials[g] for g, n in used.items()))
        reused = job.get('reused', 0)
        valid(used.get('timber', 0) + reused <= plan.timber)
        valid(type(job['gold']) is int and job['gold'] == budget(plan, used, reused))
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
    if irrigation.PENDING in pool:
        from . import farmland
        queue = pool[irrigation.PENDING]
        valid(type(queue) is dict and queue and state.extension.get('farmland'))
        for city, task in queue.items():
            valid(city in state.cities and type(task) is dict and set(task)=={'area', 'left'}
                  and all(type(n) is int for n in task.values())
                  and 0 < task['left'] <= irrigation.LABOR*task['area'])
            original = farmland.base_district(game, city, state).capacity
            total = state.extension['city_development']['cities'][city]['cropland']
            valid(original <= total and total+task['area'] <= farmland.district(game, city, state, ceiling=True).capacity)

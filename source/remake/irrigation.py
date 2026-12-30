"""Dated irrigation benefits, local maintenance and paid land clearance."""
from .works_catalog import PLANS, WATER, WATER_BY_CITY, LEGACY_WATER, CATCHMENTS

PERIOD = 36
LABOR = 20  # person-turns per km² beyond the original survey
PENDING = 'reclamation'


def level(job, turn=None):
    # An annual receipt applies to hazards and departures from the next turn.
    for entry in reversed(job.get('care', ())):
        if turn is None or entry[0] < turn:
            return entry[1]
    return 0


def due(job):
    return (job['care'][-1][0] if job['care'] else job['irrigation_since']-1) + PERIOD


def percent(key, job, city, field, turn=None, *, ceiling=False):
    if not job or job['left']:
        return 0
    if turn is not None and turn < job.get('water_since', turn+1):
        return 0
    since = job.get('irrigation_since')
    if since is None or (turn is not None and turn < since):
        if field == 'area' or key not in LEGACY_WATER or city != PLANS[key].city:
            return 0
    reach = CATCHMENTS[key][city]
    health = 100 if ceiling else 100-25*level(job, turn)
    return (getattr(WATER[key], field)*reach*health + 5000)//10000


def bonus(state, city, field, *, ceiling=False):
    if state is None or city not in WATER_BY_CITY:
        return 0
    jobs = state.extension.get('strategy_council', {}).get('public_works')
    if not jobs:
        return 0
    return sum(percent(k, jobs.get(k), city, field, ceiling=ceiling) for k in WATER_BY_CITY[city])


def shield(state, city, kind, turn):
    """Per-hit reduction. Never apply it retroactively to pre-upgrade weather."""
    if kind not in ('flood', 'drought') or city not in WATER_BY_CITY:
        return 0
    jobs = state.extension.get('strategy_council', {}).get('public_works', {})
    return min(60, sum(percent(k, jobs[k], city, kind, turn) for k in WATER_BY_CITY[city]
                       if k in jobs and jobs[k].get('irrigation_since', turn+1) <= turn))


def residual(state, city, kind, turn, loss):
    if not loss or kind not in ('flood', 'drought'):
        return loss
    return loss*(100-shield(state, city, kind, turn))//100


def requirements(key, wear):
    plan = PLANS[key]
    scale = 1 + wear
    return dict(hands=plan.crew*scale//10, fee=max(5, (plan.fee+19)//20)*scale,
                timber=((plan.timber+4)//5)*scale, tools=scale)


def price(needs, wood, tools):
    from .industry import PRICE
    return needs['fee'] + (needs['timber']-wood)*PRICE['timber'] + (needs['tools']-tools)*PRICE['tools']


def quote(state, home, key, job, supply=None):
    from . import industry, public_works
    needs = requirements(key, level(job))
    town, (keep, _) = supply or public_works.supplies(state, home)
    wood, tools = (min(needs[g], industry.stock(town, g)) if town else 0 for g in ('timber', 'tools'))
    cost = price(needs, wood, tools)
    return town, dict(**needs, gold=cost, used=[wood, tools], keep=keep, affordable=home.gold >= keep+cost)


def pay(state, home, town, offer):
    from . import industry
    home.gold -= offer['gold']
    for g, n in zip(('timber', 'tools'), offer['used']):
        if n:
            industry.consume(town, g, n)
    return [state.turn, offer['gold'], *offer['used']]


def order(state, home, data):
    from . import command_books, public_works, strategy
    strategy.check_keys(data, 'project')
    k = data['project']
    strategy.check(type(k) is str and k in WATER and PLANS[k].city == home.id)
    job = public_works.records(state).get(k)
    strategy.check(job and level(job) and 'repair' not in job and due(job) > state.turn
                   and job['care'][-1][0] < state.turn)
    town, offer = quote(state, home, k, job)
    strategy.check(offer['affordable'] and command_books.can_spend(state, home.owner, 'strategy'))
    strategy.check(assigned(state, home.id, public_works.available(state, home.id), request=k).get(k))
    command_books.spend(state, home, 'strategy')
    job['repair'] = pay(state, home, town, offer)


def details(state, key, job, capacity, supply):
    from . import command_books
    city = PLANS[key].city
    home = state.cities[city]
    wear = level(job) if job else 0
    info = dict(condition=100-25*wear, annual=requirements(key, 0),
                reaches={c: {f: percent(key, job, c, f) if job and not job['left'] else
                            (getattr(WATER[key], f)*weight+50)//100 for f in WATER[key]._fields}
                         for c, weight in CATCHMENTS[key].items() if c in state.cities})
    if job and 'care' in job:
        info['due'] = due(job)
        if 'repair' in job:
            info['paid'] = job['repair'][1]
        elif home.owner == state.player:
            _, offer = quote(state, home, key, job, supply)
            info['quote'] = offer
            if wear and job['care'][-1][0] < state.turn < due(job):
                info['can_repair'] = bool(offer['affordable'] and command_books.can_spend(state, home.owner, 'strategy')
                                          and assigned(state, city, capacity, request=key).get(key))
    return info


def pending(state, city):
    return state.extension.get('strategy_council', {}).get(PENDING, {}).get(city)


def assigned(state, city, capacity, request=None, *, building=None):
    """One finite workforce. Building first, then indivisible repairs, then fields."""
    from . import public_works
    jobs = public_works.records(state)
    if building is None:
        task = public_works.active(state, city)
        building = public_works.shift(state, city, task, capacity) if task else 0
    capacity -= building
    shifts = {}
    for k in public_works.BY_CITY.get(city, ()):
        job = jobs.get(k)
        if not job or 'care' not in job:
            continue
        if k != request and 'repair' not in job and due(job) != state.turn:
            continue
        need = requirements(k, level(job))['hands']
        shifts[k] = need if capacity >= need else 0
        capacity -= shifts[k]
    area = pending(state, city)
    if area:
        shifts[PENDING] = min(capacity, area['left'])
    return shifts


def settle(state, pool, allocations):
    """Called once from strategy.settle. All allocations predate this turn's work."""
    from . import strategy
    for city, shifts in allocations.items():
        home = state.cities[city]
        for key, hands in shifts.items():
            if key == PENDING:
                task = pool[PENDING][city]
                task['left'] -= hands
                if not task['left']:
                    state.extension['city_development']['cities'][city]['cropland'] += task['area']
                    strategy.report(state, pool, home.owner, city, 'cleared', task['area'])
                    del pool[PENDING][city]
                    if not pool[PENDING]:
                        del pool[PENDING]
                continue
            job = pool['public_works'][key]
            wear = level(job)
            if 'repair' in job:
                if not hands:
                    continue
                payment = job.pop('repair')
            else:
                payment = None
                if hands and home.owner != 'neutral':
                    town, offer = quote(state, home, key, job)
                    if offer['affordable']:
                        payment = pay(state, home, town, offer)
            if payment:
                job['care'].append([state.turn, 0, *payment])
                kind, amount = ('restored_water' if wear else 'upkeep'), payment[1]
            else:
                wear = min(4, wear+1)
                job['care'].append([state.turn, wear, state.turn, 0, 0, 0])
                kind, amount = 'neglected', 100-25*wear
            if home.owner != 'neutral':
                strategy.report(state, pool, home.owner, city, kind, amount)


def validate(job, key, settled, valid):
    valid(key in WATER and not job['left'] and 'water_since' in job and 'care' in job)
    start = job.get('irrigation_since')
    valid(type(start) is int and job['water_since'] <= start <= settled+1 and type(job['care']) is list)
    last, wear = start-1, 0

    def receipt(paid, cost, wood, tools):
        needs = requirements(key, wear)
        valid(last < paid <= last+PERIOD and (wear or paid == last+PERIOD)
              and 0 <= wood <= needs['timber'] and 0 <= tools <= needs['tools']
              and cost == price(needs, wood, tools))

    for row in job['care']:
        valid(type(row) is list and len(row)==6 and all(type(n) is int for n in row))
        turn, after, paid, cost, wood, tools = row
        valid(last < turn <= settled)
        if after:
            valid(turn == last+PERIOD and after == min(4, wear+1) and row[2:] == [turn, 0, 0, 0])
        else:
            receipt(paid, cost, wood, tools)
            valid(paid <= turn and (paid < last+PERIOD or paid == turn))
        last, wear = turn, after
    if 'repair' in job:
        row = job['repair']
        valid(wear and type(row) is list and len(row)==4 and all(type(n) is int for n in row))
        receipt(*row)
        valid(row[0] < last+PERIOD and row[0] <= settled+1)
    else:
        valid(settled < last+PERIOD)

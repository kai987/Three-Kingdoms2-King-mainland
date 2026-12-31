"""City work details for the physical mining economy. Never persist a second census."""
from collections import Counter, defaultdict
from typing import NamedTuple

from . import agriculture, mining
from .errors import GameError


class Index(NamedTuple):
    hosts: dict
    field: dict


def shipment(amount):
    return 10 + 5 * amount


def drovers(amount):
    return 4 + 2 * amount


def workshop(good):
    from .strategy import HULLS
    if good in HULLS:
        return 'shipwrights', 120
    if good in mining.RECIPES:
        return 'smelters', 100
    return 'artisans', 60


def index(state, p):
    """One read batch. Invalidate after fleet, freight, convoy or roster changes."""
    if not p or p['stage'] < 8:
        return None
    from .strategy import KEY
    field = defaultdict(Counter)
    for fleet in state.extension[KEY]['fleets'].values():
        field[fleet['base']]['sailors'] += fleet['crew']
    for team in state.extension.get('logistics', {}).get('convoys', ()):
        # A regional purchase already has a logistics team. Cargo soldiers and
        # officer escorts travel on military rolls, not as extra civilian hands.
        load = team['initial_cargo']
        field[team['source']]['porters'] += 10 + (load['grain'] + 99) // 100 + (load['gold'] + 49) // 50
    for order in state.extension[agriculture.FIELD]['freight']['contracts']:
        field[order['source']]['drovers'] += drovers(order['amount'])
    for order in p['orders']:
        for leg in order['cargo']:
            # Joint settlement may recall either half even after one has arrived.
            role = 'merchants' if 'private' in order else 'carriers'
            field[leg['from']][role] += shipment(leg['amount'])
    for order in state.extension.get('food',{}).get('orders',()):
        field[order['source']]['carriers'] += shipment(order['amount'])
    return Index(mining.districts(frozenset(state.cities)), field)


def allocate(state, p, key, batch, *, include_works=True):
    """A detail is indivisible. Prioritize deployed crews before local shifts."""
    population = state.extension['city_development']['cities'][key]['population']
    capacity = population // 10
    jobs = Counter()
    missing = 0

    def assign(job, size, *, deployed=False):
        nonlocal capacity, missing
        # In case of displacement already-deployed crews can exceed the normal
        # levy. Report uncovered posts, never count more residents than exist.
        n = min(size, capacity)
        if n < size and not deployed:
            n = 0
        jobs[job] += n
        capacity -= n
        missing += size - n
        return n == size

    field = batch.field.get(key, {})
    capacity = max(capacity, min(population, sum(field.values())))
    limit = capacity
    for job in ('sailors', 'porters', 'drovers', 'carriers'):
        assign(job, field.get(job, 0), deployed=True)
    if field.get('merchants'):
        assign('merchants', field['merchants'], deployed=True)
    storage = state.extension.get('public_granary', {}).get('safety', {}).get(key, {})
    if storage.get('work') == state.turn:
        assign('construction', storage['hands'], deployed=True)
    farm = state.extension[agriculture.FIELD]['projects'].get(key)
    if farm and farm['owner'] == state.cities[key].owner:
        # Count registered civil groups, including those still awaiting oxen.
        # Military farming is already part of the garrison.
        if farm['kind'] in agriculture.CIVIL:
            assign('farmers', 50 * agriculture.civil_teams(state, state.cities[key], farm['level']), deployed=True)
        elif farm['kind'] == 'water':
            assign('irrigation', 50 * farm['level'], deployed=True)
    staffed = [assign(*workshop(w['good'])) for w in p['towns'][key]['works']]
    sites = {}
    for site in batch.hosts.get(key, ()):
        r = p['mining'][site]
        if r['running']:
            sites[site] = assign(*mining.shift(site, r))
    # A partial crew holds available hands but cannot advance a whole job.
    # Only the additional residents needed to fill the crew are missing.
    if missing and capacity:
        jobs['standby'] = capacity
        missing -= capacity
        capacity = 0
    supply = state.extension.get('food')
    from . import han_autonomy
    if supply and supply['stage']>=3 and key in supply['cities'] and han_autonomy.inhabited(state,key):
        from .food import staffing
        for role,need in staffing(supply['cities'][key],jobs['sailors']).items():
            assign(role,need,deployed=True)
    if 'taxation' in state.extension:
        from . import taxation
        row = state.extension['taxation']['cities'][key]
        if row.get('project') and row['owner']==state.cities[key].owner:
            assign('civic',row['project']['workers'])
        needed = taxation.weave_jobs(state,key,capacity)
        if needed:
            assign('weavers',needed)
    if include_works and state.extension.get('strategy_council', {}).get('public_works'):
        from . import public_works
        task = public_works.active(state, key)
        if task or public_works.extra_due(state, key):
            from . import irrigation
            hands = max(0, public_works.quota(state, key) - (limit - capacity))
            used = public_works.shift(state, key, task, hands) if task else 0
            used += sum(irrigation.assigned(state, key, hands, building=used).values())
            assign('construction', used)
    if han_autonomy.local(state,key):
        budget=state.extension[han_autonomy.FIELD]
        if budget['month']==han_autonomy.month(state):
            assign('civic',budget['cities'][key]['labor'],deployed=True)
    return dict(population=population, other=population-limit, limit=limit,
                jobs=dict(jobs), free=capacity, shortage=missing, works=staffed, sites=sites)


def free(state, p, key, batch):
    if batch is None:
        return None
    return allocate(state, p, key, batch)['free']


def require(state, p, key, count, batch=None):
    if p['stage'] >= 8 and count > 0:
        if count > free(state, p, key, batch or index(state, p)):
            raise GameError('本城可調人力不足，請先停工或等候人員歸隊。')


def require_crew(state,p,key,count,batch=None):
    if state.extension.get('food', {}).get('stage', 0) < 3:
        return require(state, p, key, count, batch)
    if p['stage']>=8 and count>0:
        row = allocate(state,p,key,batch or index(state,p))
        if row['free']+row['jobs'].get('fishers',0)<count:
            raise GameError('本城可調人力與漁戶不足。')


def view(state):
    """Read only the player's registers, all active cities for a spectator."""
    if not state:
        return {}
    from .industry import pool
    p = pool(state)
    batch = index(state, p)
    if not batch:
        return {}
    return {key: allocate(state, p, key, batch) for key, city in state.cities.items()
            if state.player in ('observer', city.owner)}

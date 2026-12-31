"""Granary v2. The disaster clock charges each class up to its peak exposure per turn."""
from . import grain_rotation
from .view_transport import copy_json

from . import food, industry, irrigation, regional_hazards, workforce
from .errors import GameError

# Unprotected losses per ten thousand units. Earthquake rates live in quake_losses.
RATES = dict(flood=(300, 800, 1800), fire=(500, 2000, 4500), tsunami=(800, 2000, 4000),
             typhoon=(100, 400, 1000), hail=(0, 50, 200), snow=(0, 200, 600),
             drought=(0, 0, 0), locust=(0, 0, 0))
# Relative vulnerability in percent. Grain is always the reference.
CLASSES = ('meat', 'fish', 'salt', 'timber', 'cloth', 'iron', 'weapons', 'livestock')
FACTORS = {
    'flood':   (65, 95, 160, 45, 110, 12, 40, 55),
    'tsunami': (85, 110, 150, 90, 125, 30, 65, 85),
    'fire':    (90, 115, 10, 150, 160, 15, 70, 45),
    'typhoon': (55, 90, 110, 70, 95, 10, 25, 50),
    'hail':    (35, 65, 40, 10, 45, 0, 10, 150),
    'snow':    (25, 35, 90, 30, 50, 5, 15, 180),
    'quake':   (85, 90, 75, 65, 80, 40, 70, 100),
}
GOODS = dict(salt=food.SALTS, timber=('timber',), cloth=('silk', 'brocade'),
             iron=('iron', 'tools'), weapons=('bow', 'shield', 'catapult', 'vine'),
             livestock=('horses', 'pack'))


def enabled(state):
    return state.extension.get('public_granary', {}).get('version') == 2


def site(state, key):
    return state.extension['public_granary']['safety'].get(key, {})


def record(state, key):
    return state.extension['public_granary']['safety'].setdefault(
        key, dict(durability=100, fort=0, work=0, hands=0, last={}))


def protection(state, key, kind, residual, level):
    """Freeze structural protection for the incident. Later damage affects future turns."""
    row = site(state, key)
    last = row.get('last', {})
    same = last.get('turn') == state.turn
    credit = last['loss'].get('grain', 0) if same else 0
    wear = 100 - (last['initial'] if same else row.get('durability', 100))
    vulnerability = 100 + wear // (2 if kind in ('fire', 'flood', 'tsunami', 'typhoon', 'snow') else 4)
    # Trained salvage teams are included in the permanent reinforcement cost.
    guard = residual * (100-10*level) * vulnerability * (100-15*row.get('fort', 0)) // 10000
    if kind == 'flood':
        guard = irrigation.residual(state, key, kind, state.turn, guard)
    return dict(credit=credit, guard=guard)


def debit(stock, rate, credit, guard):
    return max(0, min(stock, (stock + credit) * rate * guard // 100_000_000 - credit))


def cascade(wave, causes):
    if wave:
        yield 'tsunami', RATES['tsunami'][wave-1]
    # Immediate ignition and breach are included in the earthquake receipt.
    if 'spread' in causes:
        yield 'fire', RATES['fire'][1]
    if 'outburst' in causes or 'backwater' in causes:
        yield 'flood', RATES['flood'][2 if 'outburst' in causes else 1]


def _stock(group, town, pantry):
    if group in food.KINDS:
        return sum(q['n'] for q in pantry.get('lots', ()) if q['kind'] == group and q['method'] != 'fresh')
    herd = pantry.get('herd', 0)-pantry.get('protected', 0) if group == 'livestock' else 0
    return herd + sum(town[b].get(g, 0) for b in ('stock', 'arms') for g in GOODS[group])


def _remove(group, town, pantry, count):
    if group in food.KINDS:
        food.take(pantry, count, lambda q: q['kind'] == group and q['method'] != 'fresh')
        pantry['waste'] += count
        return
    if group == 'livestock' and pantry:
        n = min(count, pantry['herd'] - pantry['protected'])
        pantry['herd'] -= n
        pantry['deaths'] += n
        count -= n
    for g in GOODS[group]:
        n = min(count, industry.stock(town, g))
        if n:
            industry.consume(town, g, n)
            count -= n
        n = min(count, town['arms'].get(g, 0))
        if n:
            town['arms'][g] -= n
            count -= n
    assert count == 0


def charge(state, city, kind, rate, *, exposure=None, cause=None, assessed=None):
    """Apply one exposure, returning only the additional grain actually debited."""
    if not rate:
        return 0
    key = city.id
    if exposure is None:
        from .facilities import _disaster_band
        residual = _disaster_band(state.extension['facilities']['cities'][key]['preparedness'])[0]
        exposure = protection(state, key, kind, residual, state.extension['public_granary']['levels'].get(key, 0))
    row = record(state, key)
    if row['last'].get('turn') != state.turn:
        row['last'] = dict(turn=state.turn, initial=row['durability'], wear=0, causes={}, loss={}, saved=0, rescued=0)
    last = row['last']
    last['causes'][cause or kind] = max(rate, last['causes'].get(cause or kind, 0))
    paid, guard = last['loss'], exposure['guard']
    grain = debit(city.grain, rate, **exposure) if assessed is None else assessed
    if row['fort']:
        raw = debit(city.grain, rate, exposure['credit'], guard * 100 // (100-15*row['fort']))
        last['saved'] = max(last['saved'], raw-grain)
    if grain and city.owner != 'neutral':
        from . import strategic_granary
        if strategic_granary.enabled(state):
            strategic_granary.spending(state, city, grain, 'warehouse')
    grain_rotation.load(state, 'salvage:'+str(state.turn)+':'+key, city, grain)
    city.grain -= grain
    paid['grain'] = paid.get('grain', 0) + grain
    # Capacity loss does not destroy an existing excess a second time.
    wear = min(last['initial'], (rate*guard + 999999)//1000000)
    if wear > last['wear']:
        row['durability'] -= wear-last['wear']
        last['wear'] = wear
    town = industry.pool(state)['towns'].get(key)
    if town is None:  # A newly split district has no physical workshops until synchronization.
        return grain
    pantry = state.extension.get('food', {}).get('cities', {}).get(key, {})
    for group, factor in zip(CLASSES, FACTORS[kind]):
        stock = _stock(group, town, pantry)
        if not stock or not factor or not guard:
            continue
        prior = paid.get(group, 0)
        # A common deterministic fractional draw keeps small industrial batches at risk.
        rounding = regional_hazards.roll(state.seed, state.turn, 'store', key, group, limit=10000)
        target = ((stock+prior)*rate*guard*factor//1_000_000 + rounding)//10000
        lost = min(stock, target-prior)
        if lost > 0:
            _remove(group, town, pantry, lost)
            paid[group] = prior + lost
    return grain


def fire_risks(game, state, weather):
    """Per 10,000 per turn. Rebuild after weather, siege, population or facility changes."""
    from . import disaster_costs
    attacked = {m['target'] for m in state.extension['travel']['marches'] if m['kind'] == 'attack'}
    current = regional_hazards.pool(state)['habitat'].get(str(state.turn), {})
    dry, wet = set(current.get('deficit', ())), set(current.get('wet', ()))
    risks = {}
    for key in state.cities:
        facility = state.extension['facilities']['cities'][key]
        residents = state.extension['city_development']['cities'][key]['population']
        cells = disaster_costs.district_cells(game.catalog.data, key, state) or 250
        density = min(6, residents // (100*cells))
        hits = weather.get(key, {})
        dryness = hits.get('drought', 0)*10 + hits.get('dust', 0)*3 + 5*(key in dry)
        ignition = 1 + density + 2*(facility['town']-1) + dryness + 30*(key in attacked)
        risks[key] = ignition * (200-facility['preparedness'])//(400 if key in wet else 200) if residents else 0
    return risks, attacked


def settle(game, state):
    """After all seismic receipts, before refugee settlement, inside the road clock."""
    weather = regional_hazards.current(state)
    risks, attacked = fire_risks(game, state, weather)
    draw = regional_hazards.roll
    affected = []
    for key, city in state.cities.items():
        hits = weather.get(key, {})
        for kind in ('typhoon', 'hail', 'snow'):
            if hits.get(kind):
                charge(state, city, kind, RATES[kind][hits[kind]-1])
        if not state.extension['city_development']['cities'][key]['population']:
            continue
        previous = site(state, key).get('last', {})
        embers = (previous.get('turn') == state.turn-1
                  and not set(previous['causes']).isdisjoint(('arson', 'fire')))
        spread = embers and draw(state.seed, state.turn, 'city-embers', key) < min(50, 10+risks[key])
        siege = key in attacked
        arson = siege and draw(state.seed, state.turn, 'siege-arson', key, limit=10000) < 45
        risk = risks[key]
        if spread or arson or draw(state.seed, state.turn, 'city-fire', key, limit=10000) < risk:
            severity = draw(state.seed, state.turn, 'fire-size', key) + (10 if arson else 0)
            level = 1 + (severity >= 72) + (severity >= 97)
            cause = 'arson' if arson else 'spread' if spread else 'fire'
            n = charge(state, city, 'fire', RATES['fire'][level-1], cause=cause)
            if state.player in (city.owner, 'observer'):
                name = game.catalog.map_cities[key]['name']
                title = {'arson':'敵軍縱火', 'spread':'餘火蔓延', 'fire':'城內失火'}[cause]
                game._note(state, f'{name}{title}，火勢{level}級，官倉另損糧{n}。')
        last = site(state, key).get('last', {})
        if city.owner == state.player and last.get('turn') == state.turn and last['wear']:
            affected.append((last['wear'], key, last['loss']['grain']))
    if affected:
        affected.sort(reverse=True)
        names = '、'.join(game.catalog.map_cities[k]['name'] for _, k, _ in affected[:3])
        total = sum(n for _, _, n in affected)
        game._note(state, f'{names}等{len(affected)}城官倉受損，合計損糧{total}。可在城政的糧倉頁修繕。')


def service(state, key, batch=None):
    row = site(state, key)
    hp, fort = row.get('durability', 100), row.get('fort', 0)
    result = dict(durability=hp, fort=fort, last=copy_json(row['last']) if 'last' in row else {}, busy=row.get('work') == state.turn)
    if result['busy'] or (hp == 100 and fort == 3):
        return result
    p = industry.pool(state)
    town = p['towns'][key]
    material = next((g for g in ('timber', 'tools') if industry.stock(town, g)), None)
    work = 'repair' if hp < 100 else 'fortify'
    gain = min(30, 100-hp) if hp < 100 else 1
    cost = 20+2*gain if hp < 100 else 100+50*fort
    labor = 25 if hp < 100 else 40
    free = workforce.free(state, p, key, batch or workforce.index(state, p))
    last = result['last']
    salvage = 0
    if work == 'repair' and last.get('turn') == state.turn:
        # Only scattered stock around a collapsed structure can be collected.
        # Do not return burnt grain or stores contaminated by inundation.
        if not set(last['causes']).intersection(('fire', 'arson', 'spread', 'flood', 'tsunami', 'quake_fire', 'quake_flood')):
            salvage = min(1000, last['loss']['grain']//10)
    result.update(work=work, gold=cost, workers=labor, free=free, material=material, gain=gain, salvage=salvage,
                  available=bool(material and free >= labor and state.cities[key].gold >= cost))
    return result


def perform(game, state, city, actor, action, *, batch=None):
    from . import facilities, public_granary
    if not enabled(state) or action not in ('repair', 'fortify'):
        raise GameError('官倉工程無效。')
    plan = service(state, city.id, batch)
    if action != plan.get('work') or not plan['available']:
        raise GameError('官倉工況已變或金錢、木材或工具、人力不足。')
    facilities._charge(state, city, actor, plan['gold'], kind='expand_granary')
    industry.consume(industry.pool(state)['towns'][city.id], plan['material'], 1)
    row = record(state, city.id)
    row.update(work=state.turn, hands=plan['workers'])
    row['durability' if action == 'repair' else 'fort'] += plan['gain']
    if plan['salvage']:
        n = min(plan['salvage'], public_granary.room(game, state, city))
        grain_rotation.unload(state, 'salvage:'+str(state.turn)+':'+city.id, city, n)
        city.grain += n
        row['last']['rescued'] = n
    return dict(kind='expand_granary', work=action, gold=plan['gold'], workers=plan['workers'],
                material=plan['material'], gain=plan['gain'], rescued=row['last'].get('rescued', 0) if plan['salvage'] else 0)


def validate(state, pool):
    def valid(n, limit):
        return type(n) is int and 0 <= n <= limit
    p = industry.pool(state)
    if (not p or p['stage'] != 8 or state.extension.get('food', {}).get('stage') != 3
            or state.extension.get('road_disasters', {}).get('version') not in (19, 20)
            or not valid(pool['ai_turn'], state.turn) or type(pool['safety']) is not dict):
        raise ValueError('Granary safety rules')
    for key, r in pool['safety'].items():
        if (key not in state.cities or type(r) is not dict or set(r) != {'durability', 'fort', 'work', 'last', 'hands'}
                or not valid(r['durability'], 100) or not valid(r['fort'], 3)
                or not valid(r['work'], state.turn) or not valid(r['hands'], 40)
                or r['hands'] not in (0, 25, 40) or bool(r['hands']) != bool(r['work'])
                or type(r['last']) is not dict):
            raise ValueError('Granary building')
        last = r['last']
        if not last:
            if r['durability'] != 100:
                raise ValueError('Missing granary loss')
            continue
        if (set(last) != {'initial', 'wear', 'turn', 'causes', 'loss', 'saved', 'rescued'}
                or not valid(last['turn'], state.turn) or not last['turn']
                or not valid(last['initial'], 100) or not valid(last['wear'], last['initial'])
                or last['initial']-last['wear'] > r['durability']
                or type(last['causes']) is not dict or not last['causes'] or not valid(last['saved'], 10**8)
                or any(k not in (*FACTORS, 'arson', 'spread', 'quake_fire', 'quake_flood') or not valid(n, 4500) for k,n in last['causes'].items())
                or type(last['loss']) is not dict or 'grain' not in last['loss']
                or any(k not in (*CLASSES, 'grain') or not valid(n, 2**53-1) for k,n in last['loss'].items())
                or not valid(last['rescued'], min(1000, last['loss']['grain']//10))):
            raise ValueError('Granary loss receipt')

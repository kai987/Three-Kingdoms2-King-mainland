"""Disaster 1.12. Short, replayable weather memory on the ten-day clock.

Rates are game parameters, not measured probabilities for ancient China.
Only rainfall classes and outcomes are retained, never random generator state.
"""
from . import seismic_belts, world_climate

WATER = ('flood', 'drought')
RATES = {
    'dust': (3, 9, 20), 'typhoon': (6, 15, 30), 'locust': (15, 35, 65),
    'cold': (3, 8, 18), 'hail': (6, 16, 32), 'snow': (2, 7, 16),
    'frost': (7, 18, 38), 'flood': (8, 22, 45), 'drought': (7, 20, 40),
}
DRY = {'northwest', 'northern_frontier', 'north_china', 'qinling_highlands'}
SOUTH = {'lingnan', 'tropical_islands', 'southern_highlands'}
# Local flood threshold per thousand per ten days, before runoff modifiers.
RAIN = (2, 2, 3, 4, 7, 11, 14, 12, 8, 4, 3, 2)


def enabled(state):
    return state.extension.get('road_disasters', {}).get('version') in seismic_belts.LINKED_VERSIONS


def rates(kind, month):
    # Frozen dormant crops and vulnerable spring growth have different exposure.
    if kind == 'cold' and month in (2, 3):
        return (6, 15, 30)
    if kind == 'frost' and month in (3, 4, 5):
        return (10, 25, 48)
    return RATES[kind]


def carry(history, month, state=None):
    """One third of physical damage for one more month, without recursion."""
    from .irrigation import residual
    previous = (month-2) % 12 + 1
    totals = {}
    for row in history[-3:]:
        for key, hits in row['hits'].items():
            totals[key] = totals.get(key, 0) + sum(
                residual(state, key, k, row['turn'], rates(k, previous)[n-1])
                if state is not None else rates(k, previous)[n-1] for k,n in hits.items())
    return {key: min(100, loss)//3 for key, loss in totals.items() if loss >= 3}


# Share of *remaining* drought damage relieved by a local storm, in percent.
# A wet neighbour or the following wet turn does not count as another storm.
RAIN_RELIEF = (25, 40, 55)


def net_crop(state, data, city):
    """Return net regional loss and incoming carry without changing the save.

    Keep the gross ledger for deterministic replay of old campaigns. Only
    reconstruct damage for a local drought followed by a typhoon. The six
    retained turns cover this month and all three turns feeding its carry.
    """
    gross = data['crop'].get(city, 0)
    brought = data.get('carry', {}).get(city, 0)
    if not gross or 'carry' not in data:
        return gross, brought
    closing = state.year*12 + state.month != data['month']
    count = 3 if closing else (state.day-1)//10 + 1
    history = data['history']
    start = max(0, len(history)-count-3)
    split = len(history)-count
    dry = False
    for i in range(start, len(history)):
        hit = history[i]['hits'].get(city)
        if hit:
            if dry and 'typhoon' in hit:
                break
            dry = dry or 'drought' in hit
    else:
        return gross, brought

    from .irrigation import residual
    month = (data['month']-1) % 12 + 1
    drought = other = 0
    incoming = 0
    for i in range(start, len(history)):
        if i == split:
            # Apply the existing one-month floor/cap once. Never turn
            # non-drought damage into a refundable part of the carry.
            incoming = min(100, drought + other)//3
            other = min(100, other)//3
            drought = incoming - other
        row = history[i]
        hit = row['hits'].get(city)
        if not hit:
            continue
        if 'typhoon' in hit:
            drought -= (drought * RAIN_RELIEF[hit['typhoon']-1] + 50)//100
        period = month if i >= split else (month-2) % 12 + 1
        for kind, grade in hit.items():
            loss = residual(state, city, kind, row['turn'], rates(kind, period)[grade-1])
            if kind == 'drought':
                drought += loss
            else:
                other += loss
    return min(gross, drought + other), incoming


# Wet months, local flood threshold per thousand and dry-season deficit
# threshold. In Bengal and the peninsular rain shadow the seasons differ.
_PROFILES = (
    ('huangzhong liangshao', (6,7,8,9), 14, 260),
    ('zhangzhung', (7,8), 6, 360),
    ('taxila mathura saketa kausambi', (6,7,8,9), 25, 340),
    ('tamralipti pataliputra campa', (6,7,8,9,10), 45, 260),
    ('ujjain paithan vijayapuri', (6,7,8,9), 27, 325),
    ('madurai anuradhapura', (10,11,12), 31, 295),
    ('pyu halin shan', (5,6,7,8,9), 18, 300),
    ('ksetra funan oceo jinlin dunxun', (5,6,7,8,9,10), 32, 235),
    ('linyi panpan langyaxiu', (9,10,11,12), 34, 205),
    ('sidiao yediao', (11,12,1,2,3), 30, 185),
    ('okjeo dongye baekje mokji saro gaya zhouhu tsushima iki matsura ito na fumi yamatai kuna toma', (6,7,8,9), 24, 175),
    ('danhan east_xianbei buyeo yilou', (6,7,8), 17, 210),
    ('kangju dayuan', (3,4,5), 9, 315),
    ('sogd merv', (2,3,4), 7, 355),
    ('khwarazm', (3,4), 3, 360),
    ('wusun yueban cheshi shule qiuci yanqi xiyu yutian wucha shanshan', (4,5,6,7), 6, 345),
)
CLIMATE = {key: (keys.split()[0], months, flood, dry) for keys, months, flood, dry in _PROFILES for key in keys.split()}
TROPICS = frozenset(
    'tamralipti madurai anuradhapura pyu halin shan ksetra funan oceo jinlin dunxun linyi panpan langyaxiu sidiao yediao'.split())


def water(catalog, data, date, turn, active, hits, draw, *, regional=False, local=False, snowing=(), protection=None):
    """Classify precipitation, then apply runoff or persistent soil deficit."""
    if not catalog.data.get('facility_rules', {}).get('disasters_enabled', True):
        return {}
    _, month, day = date
    configured = catalog.data.get('facility_disaster_cities', {})
    allowed = {k: set(configured[k]) if k in configured else active for k in WATER}
    prior = data['history'][-1]['hits'] if data['history'] else {}
    since = (day-1)//10
    paid = {kind: set() for kind in WATER}
    for row in data['history'][-since:] if since else ():
        for city, kinds in row['hits'].items():
            for kind in WATER:
                if kind in kinds:
                    paid[kind].add(city)
    last = data['habitat'].get(str(turn-1), {})
    earlier = data['habitat'].get(str(turn-2), {})
    deficits = set(last.get('deficit', ())).intersection(earlier.get('deficit', ()))
    soaked = set(last.get('wet', ()))
    record, links, zones = {}, {}, {}
    # The basin name seeds both settlement and replay. Pre-peninsula worlds
    # used Gaya. Select by saved geography even when processing a city subset.
    peninsula = 'okjeo' if regional and 'okjeo' in catalog.climate.cities else 'gaya'
    for city in sorted(active):
        site = catalog.climate.cities[city]
        region = site['climate_region_id']
        profile = CLIMATE.get(city) if regional else None
        normal = world_climate.MONTHS.get(city) if local else None
        if normal:
            normal = normal[month-1]
            region = 'basin-' + world_climate.BASIN[city]
        elif profile:
            region = 'monsoon-' + (peninsula if profile[0] == 'okjeo' else profile[0])
        if region not in zones:
            # Neighbours share a wet/dry tendency but not the same rainfall.
            zones[region] = draw('rain-band', region, limit=5)
        band = zones[region]
        low = site['elevation_class'] == 'lowland'
        river = city in catalog.disaster_river_cities
        previous = prior.get(city, {})
        now = hits.get(city, {})
        storm = previous.get('typhoon', 0)
        melt = (previous.get('snow', 0) if month in (2, 3, 4, 5)
                and (not normal or normal.mean > 0)
                and not ('cold' in now or 'snow' in now) else 0)
        rain = draw('precipitation', city, limit=1000)
        # Wet weather breaks a sequence of dry intervals. No drought under
        # current rain/snow, even in the drier northern corridors.
        wet = rain < 100 + 35*band or 'typhoon' in now or 'snow' in now or storm or melt
        dry_limit = (195 + 55*(region in DRY) - 45*(region in SOUTH)
                     + 40*(4 <= month <= 9) + 35*(2-band))
        if normal:
            if city in snowing:
                record.setdefault('snowing', []).append(city)
            wet = bool(rain < normal.wet + 24*(band-2) or 'typhoon' in now or storm or melt or city in snowing)
            dry_limit = normal.deficit + 25*(2-band)
        elif profile:
            _, months, flood, deficit = profile
            rainy = month in months
            wet = wet or (rainy and rain < 260 + 40*band)
            dry_limit = (125 if rainy else deficit) + 35*(2-band)
        dry = not wet and rain >= 1000-dry_limit
        if wet or dry:
            record.setdefault('wet' if wet else 'deficit', []).append(city)

        base = RAIN[month-1] + band + (4 if region in SOUTH else 0)
        if region in DRY and month not in (6, 7, 8):
            base = max(1, base//2)
        if normal:
            base = max(0, normal.flood + band - 2)
            if normal.mean <= 0:
                base = 0
        elif profile:
            base = (flood if rainy else 2) + band
        elif river and low:
            base *= 2
        saturated = base if city in soaked else 0
        thaw = melt * (48 if river else 20)
        storm_rain = (0, 260, 500, 730)[storm]
        threshold = base + saturated + thaw + storm_rain
        if (city in allowed['flood'] and city not in paid['flood'] and rain < threshold
                and 'snow' not in now and city not in snowing):
            if protection and city in protection and draw('irrigation', city, 'flood') < protection[city]['flood']:
                continue
            level = 1 + int(rain*2 < threshold) + int(rain*5 < threshold)
            hits.setdefault(city, {})['flood'] = level
            record.setdefault('flood', []).append(city)
            if rain >= base:
                links[city] = ('saturation' if rain < base+saturated else
                               'thaw' if rain < base+saturated+thaw else 'typhoon')
        elif (dry and (not normal or normal.mean > 0) and city in deficits and city in allowed['drought']
              and city not in paid['drought']):
            if protection and city in protection and draw('irrigation', city, 'drought') < protection[city]['drought']:
                continue
            level = 1 + int(rain >= 900) + int(rain >= 970)
            hits.setdefault(city, {})['drought'] = level
            record.setdefault('drought', []).append(city)
            links[city] = 'deficit'
    if record:
        data['habitat'][str(turn)] = record
    return links

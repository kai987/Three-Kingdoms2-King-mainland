"""Disaster 1.7–1.12. Regional weather on the existing ten-day clock.
Season windows, masks, damage and thresholds are campaign parameters.
"""
from hashlib import sha256
from . import seismic_belts, winter_climate, winter_weather, historical_disasters, linked_weather, epidemic_effects, epidemics, world_climate

VERSION = seismic_belts.REGIONAL_VERSION
NAMES = dict(dust='沙塵暴', typhoon='颱風', locust='蝗災', cold='寒潮',
             hail='雹災', snow='雪災', frost='霜災')
BATTLE_NAMES = dict(NAMES, flood='水災', drought='旱災')
# Each severity gives (crop percentage points, days, tactical grant reduction).
RULES = {
    'dust':    ((0, 1, 1), (1, 2, 2), (2, 3, 3)),
    'typhoon': ((4, 1, 2), (8, 2, 3), (12, 3, 4)),
    'locust':  ((8, 0, 0), (15, 0, 0), (24, 0, 0)),
    'cold':    ((0, 1, 1), (0, 2, 2), (0, 3, 3)),
    'hail':    ((3, 1, 1), (6, 1, 2), (9, 1, 3)),
    'snow':    ((0, 2, 1), (0, 3, 2), (0, 5, 3)),
    'frost':   ((3, 0, 0), (6, 0, 0), (10, 0, 0)),
    'flood':   ((8, 1, 1), (22, 2, 2), (45, 3, 3)),
    'drought': ((7, 0, 0), (20, 0, 0), (40, 0, 0)),
}
HARVEST_VERSION = seismic_belts.HARVEST_VERSION
EVENT = 'regional_disaster'
DETAILS = {'hazard', 'counts', 'rates'}
# Keep 1.7 and 1.8 ledgers replayable. In 1.9 only declared snow disasters
# qualify. An ordinary protective snow cover has no direct crop penalty.
CROP_RATES = {k: tuple(r[0] for r in rows) for k,rows in RULES.items()}
CROP_RATES.update(dust=(1,3,6), cold=(1,3,6), snow=(1,2,4))
SPRING_COLD = (2,5,9)


def illustrated(state):
    return state.extension.get('road_disasters', {}).get('version') in seismic_belts.HARVEST_VERSIONS


def compound(state):
    return state.extension.get('road_disasters', {}).get('version') in seismic_belts.COMPOUND_VERSIONS


def crop_cap(state):
    return 100 if compound(state) else 30


def crop_rates(kind, month, linked=False):
    if linked:
        return linked_weather.rates(kind, month)
    if kind == 'cold' and month in (2,3):
        return SPRING_COLD
    return CROP_RATES[kind]


DUST = (
    'dunhuang jiuquan zhangye wuwei jincheng xihai xijun'.split(),
    'beidi anding fengyi fufeng jingzhao hongnong xinping hedong'.split(),
    'shuofang shangjun dingxiang wuyuan yunzhong yan yuyang hejian zhongshan julu wei zhao qinghe pingyuan bohai anping dongjun henei chenliu leling guangping fanyang'.split(),
)
# One selected passage per storm. The inland fringe always weakens.
TRACKS = (
    ('luzon yizhou', 'jianan kuaiji'),
    ('luzon zhuya hepu jiaozhi jiuzhen rinan', 'yulin cangwu'),
    ('zhuya nanhai gaoliang hepu', 'cangwu shixing yulin'),
    ('yizhou jianan linhai kuaiji wujun', 'wuxing xindu danyang'),
    ('wujun guangling donghai langya', 'xiapi danyang jiujiang'),
    ('donglai beihai liaodong lelang daifang', 'qi xuantu liaoxi'),
)
# Reed beds, floodplains and river margins, independent of the owner.
HABITAT = frozenset(('fengyi fufeng jingzhao hedong henan henei chenliu yingchuan jiyin '
    'shanyang dongjun dongping donghai pengcheng qiao liang xiapi guangling jiujiang '
    'bohai hejian pingyuan leling qinghe jinan lean beihai wei julu runan ruyin hefei '
    'guangping anping zhangwu').split())
WATER_SITES = HABITAT.union(*DUST)
NORTH = {'liaodong','northern_frontier','northwest','north_china','central_plains','qinling_highlands'}
UPLAND = {'northwest','qinling_highlands','southern_highlands'}
WATCH = 5
SWARM = 8
HISTORY = 6


def pool(state):
    return getattr(state, 'extension', {}).get('road_disasters', {}).get('regional')


def roll(seed, turn, *keys, limit=100):
    data = '/'.join(map(str, ('regional-1', seed, turn, *keys)))
    return int.from_bytes(sha256(data.encode('ascii')).digest()[:8], 'big') % limit


def empty():
    return dict(month=0, history=[], crop={}, habitat={}, density={})


def winter_signal(state, region, year, month, slot):
    # Guaranteed light snowfall alone cannot become a snow disaster.
    weather = state.extension.get(winter_weather.POOL, {})
    seed = weather.get('seed') or winter_weather.seed_for(state.seed)
    if winter_climate.enabled(state):
        snow, _, _ = winter_weather._snow_event(seed, region, year, month, slot,
            winter_climate.snow_probability(state, region, month),
            winter_climate.severity_distribution(state, region), False)
        spring, _, _ = winter_weather._spring_event(seed, region, year, month, slot,
            winter_climate.spring_probability(state, region, month))
    else:
        snow, _, _ = winter_weather.snowfall(seed, region, year, month, slot)
        spring = 0
    return snow, bool(spring)


def pressure(last, dry, receding, flooded, suitable):
    # Repeated crowding, not one contact, is needed for gregarization.
    if flooded or last >= SWARM:
        return 0
    # Always give at least one turn's visible warning before a swarm.
    ceiling = 12 if last >= WATCH else SWARM - 1
    return min(ceiling, max(0, last + (2 if suitable else -2) + 2*dry + receding + (last >= WATCH)))


def events(catalog, state, data, date, turn, active):
    year, month, day = date
    slot = (day-1)//10
    hits = {}

    def draw(*keys, limit=100):
        return roll(state.seed, turn, *keys, limit=limit)

    def strike(city, kind, level):
        if city in active:
            hits.setdefault(city, {})[kind] = level

    linked = linked_weather.enabled(state)
    if not linked:
        # In legacy campaigns this insertion order is part of the saved turn log.
        _land_events(data, month, turn, active, draw, strike, linked)
    previous = data['history'][-1]['hits'] if linked and data['history'] else {}
    if draw('storm') < {5:3,6:8,7:19,8:26,9:23,10:13,11:4}.get(month,0):
        choices = (0,1,1,2,2,3,3,4,5) if 7 <= month <= 9 else (0,0,1,1,2,3)
        coast, inland = TRACKS[choices[draw('track',limit=len(choices))]]
        strength = 1+draw('storm-level',limit=3)
        for city in coast.split():
            strike(city, 'typhoon', strength)
        if strength > 1:
            for city in inland.split():
                strike(city, 'typhoon', strength-1)

    regional = seismic_belts.world_enabled(state)
    local = seismic_belts.local_climate(state)
    fronts, snowing, dust = {}, set(), []
    if regional:
        # Independent tracks. An entire basin shares the draw, not its neighbours.
        tracks = (
            ('kyushu', 'matsura ito na fumi iki tsushima', {6:1,7:3,8:6,9:6,10:2}),
            ('kinki', 'toma yamatai kuna', {7:2,8:4,9:5,10:2}),
            ('bengal', 'tamralipti ksetra', {4:1,5:3,10:4,11:4}),
            ('lanka', 'madurai anuradhapura', {5:1,10:2,11:3,12:2}),
            ('champa', 'linyi', {8:2,9:4,10:6,11:4}),
        )
        if local:
            tracks += world_climate.CYCLONES
        for basin, coast, months in tracks:
            if month in months and draw('cyclone', basin) < months[month]:
                strength = 1+draw('cyclone-level', basin, limit=3)
                for city in coast.split():
                    strike(city, 'typhoon', strength)
        if not local and month in (3,4,5) and draw('steppe-dust') < 12:
            for city in ('danhan','east_xianbei','cheshi','shule','yutian','qiuci','shanshan','xiyu'):
                if draw('dust-cell', city) < 45:
                    strike(city, 'dust', 1+draw('dust-level',city,limit=3))

    # Draw once per climate region. Local masks refine exposure within it.
    regions = {}
    for city in sorted(active):
        site = catalog.climate.cities[city]
        region = site['climate_region_id']
        if local and city in world_climate.MONTHS:
            if world_climate.exposure(city, month, fronts, draw, strike, previous.get(city,{}), data['links'], snowing):
                dust.append(city)
            continue
        if regional and city in linked_weather.TROPICS:
            continue
        north = region in NORTH
        high = region in UPLAND or site['elevation_class'] != 'lowland'
        if region not in regions:
            snow, spring = winter_signal(state, region, year, month, slot)
            wave = (month in (11,12,1,2,3) and region != 'tropical_islands'
                    and draw('front',region) < (12 if north else 5 if region!='lingnan' else 2))
            regions[region] = snow, spring, wave
        snow, spring, wave = regions[region]
        if snow >= 2 and draw('depth', city) < (60 if high or snow==3 else 32):
            strike(city,'snow',min(3,snow-1+int(high)))
        if wave and draw('cold',city) < 55:
            strike(city,'cold',1+draw('cold-level',region,limit=3 if north else 2))
        if region not in ('tropical_islands','lingnan'):
            shoulder = month in ((3,4,5,9,10) if north or high else (2,3,11))
            if shoulder:
                odds = 36 if spring or wave else 4 if high else 2
                prior_cold = previous.get(city, {}).get('cold', 0)
                frost = draw('frost',city)
                if frost < odds + 9*prior_cold:
                    strike(city,'frost',1+draw('frost-level',city,limit=3))
                    if frost >= odds:
                        data['links'][city] = ['coldFrost']
        season = (5,6,7,8,9) if north else (3,4,5,6)
        if month in season and draw('hail',city,limit=1000) < (24 if high else 10 if north else 5):
            strike(city,'hail',1+draw('hail-level',city,limit=3))
    if linked:
        causes = linked_weather.water(catalog, data, date, turn, active, hits, draw, regional=regional,
                                      local=local, snowing=snowing)
        if dust:
            wet = set(data['habitat'].get(str(turn),{}).get('wet',()))
            for city in dust:
                if city not in wet and city not in snowing and draw('dust-cell',city) < 45:
                    strike(city,'dust',1+draw('dust-level',city,limit=3))
        for city, cause in causes.items():
            data['links'].setdefault(city, []).append(cause)
        _land_events(data, month, turn, active, draw, strike, linked)
    return hits


def _land_events(data, month, turn, active, draw, strike, linked):
    wet, dry, dry_soil = set(), set(), set()
    rewetted = set()
    # Ignore dry ground superseded by later rain, including after JSON reload.
    for key in sorted(data['habitat'], key=int, reverse=True):
        record = data['habitat'][key]
        age = turn-int(key)
        rewetted.update(record.get('wet', ()))
        if 1 <= age <= 3:
            wet.update(record.get('flood', ()))
        # Dry surface soil can outlast the short habitat pulse into autumn.
        if 0 <= age <= 5:
            dry_soil.update(set(record.get('drought', ())) - rewetted)
        if 0 <= age <= 2:
            dry.update(set(record.get('drought', ())) - rewetted)
    current_water = data['habitat'].get(str(turn), {})
    flooded = set(current_water.get('flood', ()))
    raining = set(current_water.get('wet', ()))
    levels = {}
    if 4 <= month <= 10:
        for city in sorted(HABITAT & active):
            value = pressure(data['density'].get(city, 0), city in dry, city in wet,
                             city in flooded, draw('habitat',city) < 32)
            if value:
                levels[city] = value
            if value >= SWARM:
                strike(city, 'locust', min(3, 1+(value-SWARM)//2))
                if linked and (city in dry or city in wet):
                    data['links'].setdefault(city, []).append('dryLocust' if city in dry else 'receding')
    data['density'] = levels

    if draw('dust') < {2:8,3:24,4:29,5:20,6:6,10:5,11:6}.get(month,0):
        corridor = DUST[draw('dust-path',limit=len(DUST))]
        strength = 1+draw('dust-level',limit=3)
        for city in corridor:
            if draw('dust-cell',city) < (95 if city in dry_soil else 61):
                if linked and city in raining:
                    continue
                strike(city, 'dust', min(3,strength + (city in dry_soil)))
                if linked and city in dry_soil and city in active:
                    data['links'].setdefault(city, []).append('dryDust')


def effects(hits, winter=False):
    """Take the strongest simultaneous impact per dimension."""
    crop = delay = points = 0
    for kind, level in hits.items():
        loss, days, penalty = RULES[kind][level-1]
        crop = max(crop, loss)
        if not (winter and kind in ('snow','cold')):
            delay = max(delay, days)
        points = max(points, penalty)
    return crop, delay, points


def step(catalog, state, data, date, turn, active, water):
    year, month, _ = date
    stamp = year*12+month
    linked = linked_weather.enabled(state)
    if linked:
        data['links'] = {}
        data['habitat'] = {k:v for k,v in data['habitat'].items() if turn-int(k) <= 5}
    if data['month'] != stamp:
        if linked:
            data['carry'] = linked_weather.carry(data['history'], month)
        elif month == 1:
            data.update(empty())
        data.update(month=stamp, crop=data.get('carry', {}).copy())
    if water:
        data['habitat'][str(turn)] = water
    hits = events(catalog,state,data,date,turn,active)
    data['history'].append(dict(turn=turn,hits=hits))
    del data['history'][:-HISTORY]
    revised = illustrated(state)
    cap = crop_cap(state)
    combine = sum if compound(state) else max
    for city, kinds in hits.items():
        if revised:
            loss = combine(crop_rates(kind,month,linked)[level-1] for kind,level in kinds.items())
        else:
            loss = effects(kinds)[0]
        if loss:
            data['crop'][city] = min(cap, data['crop'].get(city,0) + loss)


def bulletins(hits, month, linked=False):
    # One scan for the whole map. Keep only a few examples in the headline,
    # ordered by severity and city ID irrespective of save serialization order.
    grouped = {}
    for key, local in hits.items():
        for kind, level in local.items():
            grouped.setdefault(kind, [[],[],[]])[level-1].append(key)
    for kind in NAMES:
        if kind in grouped:
            groups = grouped[kind]
            keys = [key for group in reversed(groups) for key in sorted(group)]
            yield keys, dict(hazard=kind, counts=list(map(len,groups)),
                             rates=list(crop_rates(kind,month,linked)))


def validate_event(state, row):
    d = row['details']
    if (not illustrated(state) or set(d) != DETAILS or row['audience'] != 'world'
            or row['person_ids'] or type(d['hazard']) is not str or d['hazard'] not in NAMES
            or type(d['counts']) is not list or len(d['counts']) != 3
            or any(type(n) is not int or n < 0 for n in d['counts'])
            or not 1 <= sum(d['counts']) <= len(state.cities)
            or len(row['city_ids']) != min(4,sum(d['counts']))
            or d['rates'] != list(crop_rates(d['hazard'],row['month'],linked_weather.enabled(state)))
            or any(type(n) is not int for n in d['rates'])):
        raise ValueError('Regional disaster bulletin')


def advance(game, state, monthly_losses):
    """Only called within road_disasters.settle's once-per-turn guard."""
    data = pool(state)
    water = {}
    for row in monthly_losses:
        if row['city'] in WATER_SITES:
            water.setdefault(row['disaster'], []).append(row['city'])
    step(game.catalog,state,data,(state.year,state.month,state.day),state.turn,set(state.cities),water)
    hits = data['history'][-1]['hits']
    paid = []
    linked = linked_weather.enabled(state)
    if linked:
        from . import facilities
        for kind in linked_weather.WATER:
            for key in data['habitat'].get(str(state.turn), {}).get(kind, ()):
                city = state.cities[key]
                if city.owner != 'neutral':
                    paid.append(facilities.apply_water_loss(game, state, city, kind,
                        severity=hits[key][kind], weather_roll=roll(state.seed,state.turn,'defence',key)))
    if illustrated(state):
        for keys, details in bulletins(hits,state.month,linked):
            owners = sorted({state.cities[k].owner for k in keys} - {'neutral'})
            game._emit_event(state, EVENT, city_ids=keys[:4], factions=owners,
                             audience='world', details=details)
    seen = {}
    for key, kinds in hits.items():
        if state.player in (state.cities[key].owner, 'observer'):
            for kind in kinds:
                if kind not in NAMES:
                    continue
                seen.setdefault(kind, []).append(game.catalog.map_cities[key]['name'])
    if seen:
        game._note(state, '本旬災情 · ' + '，'.join(NAMES[k]+' '+ '、'.join(v[:4]) +
                   (f'等{len(v)}城' if len(v)>4 else '') for k,v in seen.items()))
    return paid


def production_losses(state, city, date):
    # A rollover credits next month's income before starting a new ledger.
    disasters = getattr(state, 'extension', {}).get('road_disasters')
    data = disasters and disasters.get('regional')
    crop, trade = epidemic_effects.monthly(state,city,date)
    if data and date[0]*12+date[1] in (data['month'],data['month']+1):
        local = data['crop'].get(city,0)
        dated = historical_disasters.crop_floor(state,city,data['month']) if disasters.get('chronicle') else 0
        crop += local + dated if compound(state) else max(local, dated)
    return min(100,crop), trade


def crop_percent(state, city, date):
    return production_losses(state,city,date)[0]


def current(state):
    data = pool(state)
    return data['history'][-1]['hits'] if data and data['history'] else {}


def travel_delay(hits, origin, target, mode, winter):
    days = 0
    for key in (origin,target):
        local = hits.get(key)
        if not local:
            continue
        if mode == 'sea':
            days = max(days, 2*local.get('typhoon',0))
        else:
            days = max(days, effects(local,winter)[1])
    return days


def stalled(state, journey, tick):
    from .seismic_field import position
    day = tick - (state.turn-1)*10
    hits = current(state)
    if not hits or not 1 <= day <= 6:
        return False
    spot = position(journey)
    if not spot:
        return False
    days = travel_delay(hits, spot[0], spot[1], spot[2]['mode'], 'winter' in journey['supply'])
    return day <= days


def penalty(hits, day):
    return max((RULES[k][n-1][2] for k,n in hits.items() if day <= RULES[k][n-1][1]), default=0)


def view(state):
    from .road_disasters import date_at
    data = pool(state)
    winter = winter_weather.stage(state) >= 2
    hits = current(state)
    cities = {}
    revised = illustrated(state)
    combined = compound(state)
    epidemic = {}
    if epidemics.impacts(state):
        for key in epidemics.sites(state):
            amount, _ = epidemic_effects.monthly(state,key,(state.year,state.month))
            if amount:
                epidemic[key] = amount
    for key in sorted(hits.keys() | data['crop'].keys() | data['density'].keys() | epidemic.keys()):
        local = hits.get(key,{})
        n = data['density'].get(key,0)
        if not local and n < WATCH and key not in data['crop'] and key not in epidemic:
            continue
        _, days, points = effects(local,winter)
        cities[key] = dict(hits=local, watch=WATCH <= n < SWARM, density=n, crop=data['crop'].get(key,0),
                           delay=days, sea=2*local.get('typhoon',0), points=points,
                           battle=list(filter(None,(penalty(local,i) for i in range(1,6)))))
        if revised:
            cities[key]['losses'] = {kind:crop_rates(kind,state.month,linked_weather.enabled(state))[level-1]
                                     for kind,level in local.items()}
        if 'links' in data:
            cities[key]['links'] = list(data['links'].get(key, ()))
            cities[key]['carry'] = data['carry'].get(key, 0)
        if key in epidemic:
            cities[key]['epidemic_crop'] = epidemic[key]
        if combined:
            cities[key]['total_crop'] = crop_percent(state,key,(state.year,state.month))
    report = dict(cities=cities, winter=winter, past=[
        dict(date=date_at(state, r['turn']), hits=r['hits']) for r in data['history'][:-1] if r['hits']])
    if 'links' in data:
        report['linked'] = True
    if combined:
        report['compound'] = True
    return report


def validate(state, data):
    history = data.get('history') if isinstance(data,dict) else None
    linked = linked_weather.enabled(state)
    fields = set(empty()) | ({'links','carry'} if linked else set())
    kinds_allowed = RULES.keys() if linked else NAMES.keys()
    if (not isinstance(history,list) or not history or set(data) != fields
            or data['month'] != state.year*12+state.month or len(history)>HISTORY
            or any(not isinstance(data[k],dict) for k in ('crop','density','habitat'))):
        raise ValueError('Regional disaster clock')
    if linked and (not isinstance(data['links'], dict) or not isinstance(data['carry'], dict)
                   or not data['carry'].keys() <= state.cities.keys()
                   or any(type(n) is not int or not 1 <= n <= 33 for n in data['carry'].values())):
        raise ValueError('Linked weather ledger')
    for i,row in enumerate(reversed(history)):
        if (not isinstance(row,dict) or set(row) != {'turn','hits'} or type(row['turn']) is not int
                or row['turn'] != state.turn-i or not isinstance(row['hits'],dict)
                or not row['hits'].keys() <= state.cities.keys()
                or any(not isinstance(kinds,dict) or not kinds or not kinds.keys() <= kinds_allowed
                       or any(type(n) is not int or not 1 <= n <= 3 for n in kinds.values())
                       for kinds in row['hits'].values())):
            raise ValueError('Regional disaster report')
    for key,limit in [('crop',crop_cap(state)),('density',12)]:
        if not data[key].keys() <= state.cities.keys() or any(type(n) is not int or not 1 <= n <= limit
                                                            for n in data[key].values()):
            raise ValueError('Regional agricultural ledger')


def validate_loaded(game, state, items):
    """Replay this year, warming up linked weather before the year boundary."""
    from .road_disasters import date_at
    data = pool(state)
    evidence = {}
    recorded = {}
    linked = linked_weather.enabled(state)
    start = max(1,state.turn-(state.month-1)*3-(state.day-1)//10)
    # Autumn warms up the six retained slots. Breeding density resets in
    # November, so December and January need no untrusted saved initial state.
    first = max(1, start-12) if linked else start
    for item in items:
        if item['kind'] == EVENT:
            key = (item['turn'],item['details']['hazard'])
            if key in recorded or date_at(state,key[0]) != [item['year'],item['month'],item['day']]:
                raise ValueError('Regional bulletin date')
            if key[0] >= start:
                recorded[key] = (item['city_ids'],item['details'])
        if item['kind']=='city_disaster' and item['turn']+1 >= start:
            key = item['city_ids'][0]
            if linked:
                if item['turn'] >= start:
                    turn = item['turn']
                    local = evidence.setdefault(turn, {})
                    if key in local or date_at(state,turn) != [item['year'], item['month'], item['day']]:
                        raise ValueError('Linked disaster receipt')
                    local[key] = item['details']['disaster']
            elif key in WATER_SITES:
                evidence.setdefault(str(item['turn']+1),{}).setdefault(item['details']['disaster'],[]).append(key)
    cutoff = items[0]['turn'] if items and items[0]['id'] != 1 else 0
    replay = empty()
    for turn in range(first,state.turn+1):
        date = date_at(state,turn)
        active = set(game.catalog.active_city_ids(*date[:2]))
        water = {} if linked else data['habitat'].get(str(turn),{})
        if (not isinstance(water,dict) or not water.keys() <= {'flood','drought'}
                or water and (date[2]!=1 or turn==1)
                or any(not isinstance(keys,list) or not keys or sorted(set(keys))!=keys
                       or not set(keys) <= WATER_SITES & active for keys in water.values())
                or turn-1 > cutoff and water != evidence.get(str(turn),{})):
            raise ValueError('Regional rainfall evidence')
        step(game.catalog,state,replay,date,turn,active,water)
        if turn < start:
            continue
        hits = replay['history'][-1]['hits']
        if linked and any(kind not in hits.get(city, {}) for city, kind in evidence.get(turn, {}).items()):
            raise ValueError('Linked water replay')
        if illustrated(state) and turn >= cutoff:
            for keys, details in bulletins(hits,date[1],linked):
                row = recorded.pop((turn,details['hazard']),None)
                if (row is not None or turn > cutoff) and row != (keys[:4],details):
                    raise ValueError('Regional bulletin replay')
    if recorded or data != replay:
        raise ValueError('Regional disaster replay')

"""Land army quotes. No state reads in the cached physical integration."""
from functools import lru_cache
from math import ceil

SPEED = dict(plain=30, steppe=30, farm=27, hill=23, gobi=21, desert=18,
             forest=18, mountain=15, wetland=10, gorge=8)
FIELD = 'terrain_march'
STANDARD = (50, 0, 0, 0, 0)


def column(state, officers, cargo=0, reserves=0):
    if not state.extension.get(FIELD):
        return None
    if not officers:
        return STANDARD
    from .siege import THRESHOLDS, SQUAD_SLOTS, NATIVE_SQUAD_SIZE
    troops = cavalry = archers = 0
    lead = state.officers[officers[0]]
    for ref in officers:
        o = state.officers[ref]
        n = o.troops
        if not n:
            continue
        troops += n
        power = o.profile.martial_strength or 0
        a, b = THRESHOLDS[min(7,o.tier)][0 if power>=80 else 1 if power>=50 else 2]
        count = min(SQUAD_SLOTS, ceil(n/NATIVE_SQUAD_SIZE))
        size = max(NATIVE_SQUAD_SIZE, ceil(n/count))
        cavalry += max(0, n-(b-1)*size)
        archers += max(0, min(n,(b-1)*size)-(a-1)*size)
    # Include the unit train even when no extra stores have been requested.
    load = min(25, (troops+reserves+999)//1000 + (cargo+499)//500)
    return (lead.profile.leadership or 50, lead.tier, 100*cavalry//max(1,troops),
            100*archers//max(1,troops), load)


def extra_train(state, officers, stores):
    # The standard attack budget travels in the ordinary unit train. Only
    # extra reserves beyond those 30 days require additional pack animals.
    if not state.extension.get(FIELD) or not stores:
        return 0
    from .battle_supply import BUDGET_DAYS, denominator, ration_units
    from .errors import GameError
    if type(stores) is not int or stores < 0:
        raise GameError('出征備糧無效。')
    normal = ceil(ration_units(state,officers)*BUDGET_DAYS/denominator())
    return max(0,stores-normal)


def season(kind, month, elevation):
    if month in (12,1,2) and (elevation>=1000 or kind in ('mountain','gorge','steppe')):
        return 85
    if 6<=month<=8:
        if kind in ('desert','gobi','wetland'):
            return 80
        if kind in ('forest','gorge','mountain','farm'):
            return 90
    return 100


def physical(key, reverse, month):
    # season() has three distinct regimes. Only the static terrain
    # integral is shared; weather, hazards and formation remain live.
    period = 1 if month in (12, 1, 2) else 6 if 6 <= month <= 8 else 4
    return _physical(key, reverse, period)


@lru_cache(maxsize=8192)
def _physical(key, reverse, month):
    from .terrain_tables import ROADS
    from . import bohai_survey
    if key in bohai_survey.TERRAIN:
        parts = bohai_survey.TERRAIN[key]
    elif key in ROADS:
        parts = ROADS[key]
    else:
        from .diannong import TERRAIN
        from . import shu_roads
        from .historic_roads import SAMPLES
        parts = SAMPLES[key] if key in SAMPLES else shu_roads.SAMPLES if key == shu_roads.PHYSICAL else TERRAIN[key]
    totals = {}
    for kind,grade,metres,height,gradient in (reversed(parts) if reverse else parts):
        slope = -gradient if reverse else gradient
        incline = 100 - min(55, max(0,slope)//2 + max(0,-slope-35)//3)
        altitude = next((v for h,v in ((5000,30),(4500,45),(3500,65),(2500,85),
                                        (1800,90),(1000,95)) if height>=h), 100)
        rate = SPEED[kind] * (80,100,110)[grade] * incline * altitude * season(kind,month,height)
        item = totals.setdefault(kind, [0,0.0])
        item[0] += metres
        item[1] += metres*100000/rate
    return tuple((kind,*v) for kind,v in totals.items())


physical.cache_clear = _physical.cache_clear
physical.cache_info = _physical.cache_info


def price(data, raw, leg, month, profile):
    if profile is None or not leg or leg['mode']!='land':
        return leg
    key = raw['id'],round(raw['distance_km']*1000),raw.get('peak_m',0)
    lead,tier,cav,arch,load = profile
    efficiency = 100 + (lead-50)//5 + 2*tier - load
    direction = raw['from'] != leg['from']
    duration = 0
    split = {}
    rain = (leg.get('hazard') or {}).get('kind') == 'ziwu_rain'
    for kind,metres,days in physical(key, direction, month):
        horse = 30 if kind in ('plain','steppe','farm') else -25 if kind in ('gorge','mountain','wetland','forest') else 0
        troops = 10000 + horse*cav - 5*arch
        value = days*(2 if rain else 1)*1000000/(efficiency*troops)
        split[kind] = [metres, round(value*1000)]
        duration += value
    fixed = raw.get('bridge_days',0)+raw.get('transfer_days',0)
    days = max(1,ceil(duration*100/data.get('_test_speed',100)))+fixed
    result = dict(leg,days=days, column=list(profile), terrain_time=split)
    if 'plateau' in leg:
        from .plateau_march import estimate
        estimates = dict(leg['plateau']['estimates'])
        estimates[leg['from']] = estimate(leg['id'],leg['from'],days)
        result['plateau'] = dict(leg['plateau'],estimates=estimates)
    return result


def restored(state,data,raw,leg,stored,month):
    if 'column' not in stored:
        return leg
    p = stored['column']
    if (not state.extension.get(FIELD) or leg['mode']!='land' or not isinstance(p,list)
            or len(p)!=5 or any(type(x)is not int or not 0<=x<=cap for x,cap in zip(p,(100,7,100,100,25)))
            or not p[0] or p[2]+p[3]>100):
        raise ValueError('Invalid march column')
    return price(data,raw,leg,month,p)

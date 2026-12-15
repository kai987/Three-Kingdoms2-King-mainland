"""Public seasonal estimates for V2.3.1. Actual travel uses winter_travel.day."""
from functools import lru_cache
from itertools import chain, repeat
from types import SimpleNamespace
from typing import NamedTuple

from . import logistics_rules as rules, winter_climate as climate, winter_travel as travel
from . import winter_weather as weather
from .winter_forecast_normals import RIVER_NORMALS, ROAD_NORMALS

FIELD = climate.FORECAST_FIELD
VERSION = climate.FORECAST_VERSION
SHARES = 10_000
DAY = 1_000
VISIBLE_DAYS = 20
MAX_DAYS = 720
LAND = ('plain','mountain','desert')
PROFILE_KEYS = ('monthly_snow_probability','regional_snow_severity','regional_snow_depth',
                'revised_cold_profile','spring_cold_exposure')


class Rates(NamedTuple):
    work: int
    food: int
    cargo: int
    frozen: int


class Projection(NamedTuple):
    days: int
    food: int
    cargo: int
    waiting: int
    waiting_food: int
    visible_delay: int
    visible_food: int
    freeze: int
    reaches: tuple
    bounded: bool


def enabled(state):
    return state.extension.get(FIELD) == VERSION


def _published(flags):
    return SimpleNamespace(extension={weather.POOL:{'options':dict(flags)}})


@lru_cache(maxsize=6_144)
def _normal_rows(flags,mode,region,reach,slot):
    options = dict(flags)
    rare = options.get('exceptional_cold_wave',False)
    full = all(options.get(key) for key in PROFILE_KEYS)
    if full:
        if reach in RIVER_NORMALS[rare] and mode not in LAND and mode!='sea':
            return RIVER_NORMALS[rare][reach][slot]
        if mode in LAND:
            return ROAD_NORMALS[rare][region][slot][0]
        counts = [0,0,0,0]
        for snow,_,weight in ROAD_NORMALS[rare][region][slot][0]:
            counts[snow]+=weight
        return tuple((snow,0,weight) for snow,weight in enumerate(counts) if weight)
    exposed = climate.seasonal_exposure(_published(flags),region,slot//3+1)
    clear = SHARES-sum(row[-1] for row in exposed)
    return ((0,0,clear),)+tuple((snow,road if mode in LAND else 0,w) for snow,road,w in exposed)


# Published distributions recur across many regions, reaches and ten-day
# slots. Only mode, the complete distribution and risk weighting enter here.
@lru_cache(maxsize=2048)
def _rates(mode,distribution,conservative):
    outcomes=[]
    for snow,condition,share in distribution:
        road, ice = (condition,0) if mode in LAND else (snow,condition)
        speed, food, cargo = travel._medium(mode,snow,road,ice,True)
        if not speed:
            food = weather.WARMTH[snow]*rules.RATION_SCALE//100
            cargo = 0
        outcomes.append((speed*rules.DAY_TICKS,food,cargo,share))
    issue = sum(share for work,_,_,share in outcomes if not work)
    counts = [sum(row[index]*row[3] for row in outcomes)//SHARES for index in range(3)]
    if conservative and len(outcomes)>1:
        # Weight the slowest quarter once, including slow water and standing ice.
        tail = [0,0,0]
        left = SHARES//4
        for row in sorted(outcomes,key=lambda rate:(rate[0],-rate[1],-rate[2])):
            share = min(left,row[3])
            for index in range(3):
                tail[index] += row[index]*share
            left -= share
            if not left:
                break
        counts = [(2*mean+total*4//SHARES)//3 for mean,total in zip(counts,tail,strict=True)]
        issue = (2*issue+min(SHARES,4*issue))//3
    return Rates(*counts,issue)


@lru_cache(maxsize=6_144)
def _normal_rates(flags,mode,region,reach,slot,conservative):
    return _rates(mode,_normal_rows(flags,mode,region,reach,slot),conservative)


@lru_cache(maxsize=4_096)
def _depth_profile(flags,region,ordinal,depth,cold):
    public = _published(flags)
    carry = []
    for ahead in range(VISIBLE_DAYS):
        if ahead:
            month = (ordinal+ahead)%360//30+1
            level = cold if ahead<3 else climate.cold_normal(public,region,month)
            depth = max(0,depth-weather.MELT[level])
        carry.append(2 if depth>=5 else int(depth>0))
    return tuple(carry)


@lru_cache(maxsize=4_096)
def _ice_profile(flags,region,ordinal,index,status,sensitivity,cold):
    public = _published(flags)
    states = [status]
    for ahead in range(1,VISIBLE_DAYS):
        month = (ordinal+ahead)%360//30+1
        level = cold if ahead<3 else climate.cold_normal(public,region,month)
        index,status = weather.ice_step(index,status,level,sensitivity)
        states.append(status)
    return tuple(states)


@lru_cache(maxsize=8_192)
def _conditional_rates(flags,mode,region,reach,slot,grade,visible_ice,snow,confidence,conservative):
    normal = _normal_rows(flags,mode,region,reach,slot)
    if mode in LAND:
        updated=tuple((max(observed,snow),max(road,grade,snow),w) for observed,road,w in normal)
    else:
        updated=tuple((max(observed,snow),visible_ice if visible_ice is not None else condition,w)
                      for observed,condition,w in normal)
    baseline = _rates(mode,normal,conservative)
    visible = _rates(mode,updated,conservative)
    return Rates(*((a*(VISIBLE_DAYS-confidence)+b*confidence)//VISIBLE_DAYS
                   for a,b in zip(baseline,visible,strict=True)))


@lru_cache(maxsize=4_096)
def _base(legs):
    days = weight = 0
    for parts,_ in legs:
        work = sum(amount for _,amount in parts)
        section = rules.ceil_div(work,travel.QUANTA)
        numerator = sum(amount*rules.MARCH_SUPPLY_PERCENT[part.mode]*rules.DAY_TICKS for part,amount in parts)
        numerator += (section*travel.QUANTA-work)*rules.RATION_SCALE
        days += section
        weight += numerator//travel.QUANTA
    return days,weight


@lru_cache(maxsize=4096)
def _normal_step(remain, block, rate):
    """Pure integer work for an unfrozen interval at its published rates."""
    time = min(block, rules.ceil_div(remain * DAY, rate.work) if rate.work else block)
    return time, max(0, remain - time * rate.work // DAY), time * rate.food, time * rate.cargo


def _project(legs,ordinal,start,flags,visible,ice,conservative,*,meals=None):
    elapsed = rations = loss = waiting = waiting_food = visible_delay = visible_food = freeze = 0
    exposed = set()
    for parts, rest in legs:
        for part, remain in parts:
            mode, _, region, reach = part
            while remain and elapsed < MAX_DAYS*DAY:
                ahead = start+elapsed//DAY
                slot = (ordinal+ahead)%360//10
                normal = _normal_rates(flags,mode,region,reach,slot,conservative)
                rate = normal
                known_ice = None
                if ahead < VISIBLE_DAYS:
                    pack, public_snow = visible[region]
                    known_ice = ice[reach][ahead] if reach in ice else None
                    snow = public_snow if ahead<2 else 0
                    if pack[ahead] or known_ice is not None or snow:
                        rate = _conditional_rates(flags,mode,region,reach,slot,pack[ahead],
                                                  known_ice,snow,VISIBLE_DAYS-ahead,conservative)
                    block = DAY-elapsed%DAY
                    # At a day boundary, full days at identical published rates
                    # subtract exactly an integer number of days' work. Stop at
                    # the next normal-rate slot or the end of visible weather.
                    if (block == DAY and ahead >= 0 and remain > rate.work and not rate.frozen
                            and known_ice is None and not snow):
                        span = min(VISIBLE_DAYS-ahead, 10-(ordinal+ahead)%10)
                        if span > 1 and not any(pack[ahead:ahead+span]):
                            block = span*DAY
                else:
                    block = (10-(ordinal+ahead)%10)*DAY-elapsed%DAY
                # The date, visible conditions, conservative weighting and
                # next boundary have already selected this exact rate/block.
                # At the unmodified, unfrozen rate all delay deltas are zero.
                if rate is normal and not rate.frozen:
                    time, remain, food, cargo = _normal_step(remain, block, rate)
                else:
                    time = min(block, rules.ceil_div(remain*DAY,rate.work) if rate.work else block)
                    remain = max(0,remain-time*rate.work//DAY)
                    food, cargo = time*rate.food, time*rate.cargo
                    waiting += time*rate.frozen
                    waiting_food += food*rate.frozen//SHARES
                    visible_delay += time*max(0,normal.work-rate.work)//travel.QUANTA
                    visible_food += time*max(0,rate.food-normal.food)*(SHARES-rate.frozen)//SHARES
                    freeze = max(freeze,rate.frozen)
                    if reach is not None and rate.frozen>=SHARES//5:
                        exposed.add(reach)
                if meals is not None:
                    for boundary in range((elapsed//DAY+1)*DAY,elapsed+time+1,DAY):
                        meals.append((rations+(boundary-elapsed)*rate.food)//DAY)
                rations += food
                loss += cargo
                elapsed += time
            if remain:
                return Projection(MAX_DAYS,rations//DAY,loss//DAY,waiting//(DAY*SHARES),
                                  waiting_food//DAY,visible_delay//DAY,visible_food//DAY,
                                  freeze,tuple(sorted(exposed)),True)
        night = -elapsed%DAY
        if night:
            ahead = start+elapsed//DAY
            slot = (ordinal+ahead)%360//10
            warmth = sum(weather.WARMTH[snow]*w for snow,_,w in _normal_rows(flags,'plain',rest,None,slot))
            rations += night*warmth*rules.RATION_SCALE//(100*SHARES)
            elapsed += night
            if meals is not None:
                meals.append(rations//DAY)
    return Projection(elapsed//DAY,rations//DAY,loss//DAY,waiting//(DAY*SHARES),
                      waiting_food//DAY,visible_delay//DAY,visible_food//DAY,
                      freeze,tuple(sorted(exposed)),False)


@lru_cache(maxsize=4_096)
def _route(legs,ordinal,start,options,marks,ice_marks,conservative):
    seen = {region:(_depth_profile(options,region,ordinal,depth,cold),snow)
            for region,depth,snow,cold in marks}
    ice = {reach:_ice_profile(options,region,ordinal,index,status,sensitivity,cold)
           for reach,region,index,status,sensitivity,cold in ice_marks}
    return _project(legs,ordinal,start,options,seen,ice,conservative)


def _legs(game,quote,position,stop):
    legs=[]
    end=0
    for leg in quote['routes']:
        start,end=end,end+leg['days']*travel.QUANTA
        if end<=position:
            continue
        if stop is not None and stop<=start:
            break
        parts=travel._parts_for_leg(game,leg)
        sections=travel._clipped_parts(parts,max(0,position-start),None if stop is None else stop-start)
        if sections:
            legs.append((sections,game.catalog.climate.cities[leg['to']]['climate_region_id']))
    return tuple(legs)


@lru_cache(maxsize=1_024)
def _profile(legs, ordinal, start, options, marks, ice_marks):
    seen = {region: (_depth_profile(options, region, ordinal, depth, cold), snow)
            for region, depth, snow, cold in marks}
    ice = {reach: _ice_profile(options, region, ordinal, index, status, sensitivity, cold)
           for reach, region, index, status, sensitivity, cold in ice_marks}
    meals = []
    result = _project(legs, ordinal, start, options, seen, ice, True, meals=meals)
    return result, tuple(meals)


def _projection_inputs(game, state, quote, position, stop):
    # Both army meals and supply quotes read these physical sections. Departure
    # time and risk policy affect the projections, not the route observations.
    cache = travel.projection_inputs(game, state, quote)
    key = position, stop
    if cache is not None and key in cache:
        return cache[key]
    pool = state.extension[weather.POOL]
    legs = _legs(game, quote, position, stop)
    parts = {part for sections, _ in legs for part, _ in sections}
    marks = tuple((region, cell['depth'], cell['severity'], cell['cold'])
                  for region in sorted({p.region for p in parts}) for cell in (pool['regions'][region],))
    ice_marks = []
    for reach_id in sorted({p.reach for p in parts if p.reach in pool['ice']}):
        reach = game.catalog.climate.reaches[reach_id]
        cell = pool['ice'][reach_id]
        region = reach['freeze_region_id']
        ice_marks.append((reach_id, region, cell['index'], cell['state'], reach['freeze_sensitivity'],
                          pool['regions'][region]['cold']))
    inputs = legs, tuple(sorted(pool['options'].items())), marks, tuple(ice_marks)
    if cache is not None:
        cache[key] = inputs
    return inputs


def ration_profile(game, state, quote, *, position, stop, ordinal, start_in):
    """Dated public projection, including each physical checkpoint's final meal."""
    legs, options, marks, ice_marks = _projection_inputs(game, state, quote, position, stop)
    return _profile(legs, ordinal, start_in, options, marks, ice_marks)


def estimate(game, state, quote, *, position=0, stop=None, start_in=0, conservative=False):
    quotes = travel._planning_forecasts(game, state, quote)
    if quotes is None:
        return _estimate_uncached(game, state, quote, position=position, stop=stop,
                                  start_in=start_in, conservative=conservative)
    key = position, stop, start_in, conservative
    if key not in quotes:
        quotes[key] = _estimate_uncached(game, state, quote, position=position, stop=stop,
                                        start_in=start_in, conservative=conservative)
    # Callers augment their own quotes; the stored facts include no mutable subfields.
    return quotes[key].copy()


def _estimate_uncached(game,state,quote,*,position=0,stop=None,start_in=0,conservative=False):
    legs, options, marks, ice_marks = _projection_inputs(game, state, quote, position, stop)
    ordinal=weather.ordinal((state.year,state.month,state.day))%360
    result=_route(legs,ordinal,start_in,options,marks,ice_marks,conservative)
    base, base_food=_base(legs)
    blocked=travel.closed_at_node(state,quote,position)
    if blocked is None and legs:
        blocked=travel.medium(state,legs[0][0][0][0])[3]
    return _description(base, base_food, result, blocked)


def _description(base, base_food, result, blocked):
    delay=max(0,result.days-base)
    wait=min(delay,result.waiting)
    visible=min(delay-wait,result.visible_delay)
    extra=result.food-base_food
    wait_food=min(max(0,extra),result.waiting_food)
    visible_food=min(max(0,extra-wait_food),result.visible_food)
    return dict(base_days=base,expected_arrival_days=result.days,
                visible_weather_extra_days=visible,seasonal_extra_days=delay-wait-visible,
                predicted_ice_wait_days=wait,currently_blocked=blocked,seasonal_freeze_risk=result.freeze,
                base_ration_weight=base_food,total_ration_weight=result.food,
                visible_weather_extra_weight=visible_food,seasonal_extra_weight=extra-wait_food-visible_food,
                waiting_ration_weight=wait_food,cargo_loss_weight=result.cargo,extra_days=delay,
                extra_weight=max(0,extra),reaches=result.reaches,bounded=result.bounded)


@lru_cache(maxsize=2048)
def _clear_slots(flags, first, mode, region, reach):
    """Consecutive slots with a single outcome under both weightings."""
    for i in range(36):
        if _normal_rows(flags, mode, region, reach, (first+i) % 36) != ((0, 0, SHARES),):
            return i
    return 36


@lru_cache(maxsize=2048)
def _clear_leg(parts, days):
    """Date-independent arithmetic only. No campaign or weather objects."""
    if not parts or sum(p.work for p in parts) != days * travel.QUANTA:
        return None
    # In a clear interval one elapsed tick completes exactly SPEED_UNIT work.
    # Finish each section separately. Round up to a full day once at the stop.
    ticks = food = cargo = base = 0
    for part in parts:
        duration = rules.ceil_div(part.work, travel.SPEED_UNIT)
        rate = _rates(part.mode, ((0, 0, SHARES),), False)
        ticks += duration
        food += duration * rate.food
        cargo += duration * rate.cargo
        base += part.work * rules.MARCH_SUPPLY_PERCENT[part.mode] * rules.DAY_TICKS
    night = -ticks % DAY
    return ((ticks+night)//DAY, base//travel.QUANTA,
            food + night*rules.RATION_SCALE, cargo, night)


class ClearPrices:
    """Calm prices bound to one verified, dated route book, including returns.

    A change to observed ice or weather replaces the book before pricing.
    A missing certificate always delegates to the ordinary dated forecast.
    """

    def __init__(self, game, state):
        if weather.movement(state):
            raise ValueError('An active weather observation requires the full forecast')
        self.game = game
        self.pool = state.extension[weather.POOL]
        self.flags = tuple(sorted(self.pool['options'].items()))
        self.ordinal = weather.ordinal((state.year, state.month, state.day)) % 360
        self.limits = {}
        self.legs = {}
        self.prices = {}

    def _limit(self, mode, region, reach):
        key = mode, region, reach
        if key not in self.limits:
            slots = _clear_slots(self.flags, self.ordinal//10, mode, region, reach)
            end = slots*10 - self.ordinal%10
            if end > 0 and reach in self.pool['ice']:
                spec = self.game.catalog.climate.reaches[reach]
                zone = spec['freeze_region_id']
                water = self.pool['ice'][reach]
                grades = _ice_profile(self.flags, zone, self.ordinal, water['index'], water['state'],
                                      spec['freeze_sensitivity'], self.pool['regions'][zone]['cold'])
                for day, grade in enumerate(grades):
                    if grade:
                        end = min(end, day)
                        break
            self.limits[key] = end
        return self.limits[key]

    def _leg(self, leg):
        parts = travel._parts_for_leg(self.game, leg)
        end = MAX_DAYS
        for part in parts:
            end = min(end, self._limit(part.mode, part.region, part.reach))
            if end <= 0:
                return None
        terms = _clear_leg(parts, leg['days'])
        if terms is None:
            return None
        elapsed, base, food, cargo, night = terms
        if night:
            region = self.game.catalog.climate.cities[leg['to']]['climate_region_id']
            end = min(end, self._limit('plain', region, None))
        return end, elapsed, base, food, cargo

    def _price(self, route):
        latest = MAX_DAYS
        days = base = food = cargo = quoted = 0
        for leg in route['routes']:
            key = id(leg)
            if key not in self.legs:
                self.legs[key] = leg, self._leg(leg)
            row = self.legs[key][1]
            if row is None:
                return None
            end, duration, weight, meals, loss = row
            days += duration
            latest = min(latest, end-days)
            if latest < 0:
                return None
            base += weight
            food += meals
            cargo += loss
            quoted += leg['days']
        if not days or days >= MAX_DAYS or quoted != route['days']:
            return None
        projection = Projection(days, food//DAY, cargo//DAY, 0, 0, 0, 0, 0, (), False)
        return latest, _description(quoted, base, projection, None)

    def get(self, route, offset):
        key = id(route)
        if key not in self.prices:
            self.prices[key] = route, self._price(route)
        price = self.prices[key][1]
        if price is not None and 0 <= offset <= price[0]:
            return price[1].copy()
        return None


def _unfrozen_leg(game, leg, ice, seasonal):
    parts = travel._parts_for_leg(game, leg)
    return (0 < len(parts) <= DAY and leg['days'] > 0
            and sum(p.work for p in parts) == leg['days'] * travel.QUANTA
            and not any(p.reach in ice or p.reach in seasonal for p in parts)
            and not any(r['reach_id'] in ice for r in leg.get('river_segments', ())))


def unfrozen_window(game, state, route, legs):
    """Inclusive day bounds for a positive, ice-independent whole journey.

    Under either weighting, an unfrozen part completes between half and
    all of a normal day's work per day. Both limits are integral per tick.
    Each part can round up by <1 tick, then the leg ends at a day boundary.
    Decline the proof for any possible freeze or forecast-horizon cutoff.
    """
    days = route['days']
    latest = 2 * days + len(route['routes'])
    if days <= 0 or latest >= MAX_DAYS:
        return None
    pool = state.extension[weather.POOL]
    ice = pool['ice']
    seasonal = RIVER_NORMALS[pool['options'].get('exceptional_cold_wave', False)]
    total = 0
    for leg in route['routes']:
        key = id(leg)
        if key not in legs:
            legs[key] = leg, _unfrozen_leg(game, leg, ice, seasonal)
        if not legs[key][1]:
            return None
        total += leg['days']
    return (days, latest) if total == days else None


def stationary_weight(state,region,days,current,*,start_in=0):
    """Current warmth or the higher published stationary upper-tail charge."""
    pool = state.extension[weather.POOL]
    flags = tuple(sorted(pool['options'].items()))
    ordinal = weather.ordinal((state.year,state.month,state.day))%360
    total = 0
    for ahead in range(start_in,start_in+days):
        slot = (ordinal+ahead)%360//10
        rows = _normal_rows(flags,'plain',region,None,slot)
        weights = [(weather.WARMTH[snow]*rules.RATION_SCALE//100,share) for snow,_,share in rows]
        mean = sum(weight*share for weight,share in weights)//SHARES
        left,tail = SHARES//4,0
        for weight,share in sorted(weights,reverse=True):
            count = min(left,share)
            tail += weight*count
            left -= count
            if not left:
                break
        total += max(current,(2*mean+tail*4//SHARES)//3)
    return total


def net_cargo(grain,estimate,remainder=0):
    """Approximate the rolling cargo debit with the mean per-day exposure."""
    days=max(1,estimate['expected_arrival_days'])
    return _net_cargo(grain,estimate['cargo_loss_weight'],days,remainder)


@lru_cache(maxsize=8_192)
def _net_cargo(grain,total_weight,days,remainder):
    weight,extra=divmod(total_weight,days)
    if not grain or not (weight or extra):
        return grain
    # The first extra days carry one additional unit of exposure.
    rates = chain(repeat(weight + 1, extra), repeat(weight, days - extra))
    return rules._apply_weights(grain, remainder, rates)[0]


def snowpack_risk(state, region, *, days=10):
    pool=state.extension[weather.POOL]
    row=pool['regions'][region]
    options=tuple(sorted(pool['options'].items()))
    ordinal=weather.ordinal((state.year,state.month,state.day))%360
    slot=(ordinal+days)%360//10
    public=sum(share for _,road,share in _normal_rows(options,'plain',region,None,slot) if road)
    if days>=VISIBLE_DAYS:
        return public
    observed=bool(_depth_profile(options,region,ordinal,row['depth'],row['cold'])[days])
    return (public*days+(SHARES if observed else 0)*(VISIBLE_DAYS-days))//VISIBLE_DAYS


def trip(game,state,outbound,back=None,*,position=0):
    normal=estimate(game,state,outbound,position=position)
    conservative=estimate(game,state,outbound,position=position,conservative=True)
    result=dict(normal,conservative_arrival_days=max(normal['expected_arrival_days'],
                                                    conservative['expected_arrival_days']),
        conservative_ration_weight=max(normal['total_ration_weight'],conservative['total_ration_weight']),
        conservative_cargo_loss_weight=max(normal['cargo_loss_weight'],conservative['cargo_loss_weight']))
    if back is not None:
        returning=estimate(game,state,back,start_in=normal['expected_arrival_days'])
        result.update(return_ration_weight=returning['total_ration_weight'],
                      return_freeze_risk=returning['seasonal_freeze_risk'],
                      return_departure_days=normal['expected_arrival_days'],
                      return_arrival_days=normal['expected_arrival_days']+returning['expected_arrival_days'])
    return result


def cache_stats():
    return dict(route=_route.cache_info()._asdict(),normal=_normal_rates.cache_info()._asdict(),
                visible=_conditional_rates.cache_info()._asdict())

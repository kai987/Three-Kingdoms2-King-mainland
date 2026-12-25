"""Pure route-time and troop-loss arithmetic for explicit hazard catalogs.

These are the user's game rules, not historical casualty measurements or a
weather forecast.  Quotes never draw random numbers or mutate raw route data.
The campaign runtime owns random storm severity and exactly-once settlement.
"""
from math import ceil, cos, isfinite, radians

from . import march_core


def _json_numbers(value):
    """Clone JSON data using the same integral-number spelling as browsers.

    Python emits ``50.0`` while JSON.stringify emits ``50``. Keep newly
    quoted route data stable across a browser save download without changing
    the checksum format.
    """
    if type(value) in (str, int, bool) or value is None:
        return value
    if isinstance(value, dict):
        return {key: _json_numbers(item) for key, item in value.items()}
    if isinstance(value, list):
        # Geometry dominates this copy. A pair of plain integer coordinates
        # needs a new list, but neither immutable component needs conversion.
        return [item.copy() if type(item) is list and len(item) == 2
                and type(item[0]) is int and type(item[1]) is int else _json_numbers(item)
                for item in value]
    if type(value) is float and value.is_integer():
        return int(value)
    return value


def _matches_direction(route, source, target):
    if source == target:
        return False
    a, b = route['from'], route['to']
    return (source, target) == (a, b) or (
        (source, target) == (b, a) and route.get('one_way') is not True)


def route_allowed(data, route, source, target):
    """Whether this immutable leg can be traversed in the requested direction."""
    if not _matches_direction(route, source, target):
        return False
    policy = data['travel_hazards']
    yinping = policy.get('yinping', {})
    start, end = yinping.get('from', 'yinping'), yinping.get('to', 'shujun')
    if route.get('mode') == 'land' and {source, target} == {start, end}:
        return source == start and target == end
    return True


def _fixed_hazard(kind, label, numerator, denominator, *, month, season=None):
    percent = _json_numbers(100 * (denominator - numerator) / denominator)
    return dict(kind=kind, label=label, season=season, wind=None,
                month=month, survival_numerator=numerator,
                survival_denominator=denominator, loss_percent=percent,
                loss_percent_min=percent, loss_percent_max=percent)


def _monsoon(policy, month):
    rule = policy.get('monsoon', {})
    if month in rule.get('southwest_months', [5, 6, 7, 8, 9]):
        # Southwest monsoon means wind FROM southwest, travelling northeast.
        return rule, 'southwest_monsoon', (1, 1), '西南季风'
    if month in rule.get('northeast_months', [10, 11, 12, 1, 2, 3]):
        return rule, 'northeast_monsoon', (-1, -1), '东北季风'
    return rule, None, None, None


def _river_number(value, message, *, zero=False):
    if type(value) not in (int, float) or not isfinite(value) or (value < 0 if zero else value <= 0):
        raise ValueError(message)
    return value


def _river_leg(rules, route, leg, source, plain_speed):
    """Quote surveyed river reaches without sea weather or casualty rolls.

    ``downstream_from`` names the endpoint from which a reach is downstream;
    an explicit null marks still lake water. ``speed_key`` selects that reach's
    historical-reference speed table, rather than inferring flow from pixels.
    Land access and one embarkation are charged once for the whole city link.
    """
    segments = route.get('river_segments')
    speeds = rules.get('river_speeds')
    if not isinstance(segments, list) or not segments or not isinstance(speeds, dict):
        raise ValueError('Invalid river segments or speeds')
    water_time, quoted = 0, []
    for segment in segments:
        if not isinstance(segment, dict) or 'downstream_from' not in segment:
            raise ValueError('Invalid river segment flow')
        downstream = segment['downstream_from']
        if downstream is not None and downstream not in (route['from'], route['to']):
            raise ValueError('Invalid river segment flow')
        flow = 'still' if downstream is None else 'downstream' if source == downstream else 'upstream'
        table = speeds
        if 'speed_key' in segment:
            key = segment['speed_key']
            if not isinstance(key, str) or not isinstance(speeds.get(key), dict):
                raise ValueError('Invalid river speed table')
            table = speeds[key]
        speed = _river_number(table.get(flow), 'Invalid river speed')
        distance = _river_number(segment.get('distance_km'), 'Invalid river segment distance')
        water_time += distance / speed
        # evaluate_leg has already made a detached, normalized copy.
        item = leg['river_segments'][len(quoted)]
        item.update(flow=flow, speed_km_per_day=_json_numbers(speed))
        quoted.append(item)
    land = _river_number(route.get('land_km', 0), 'Invalid river land distance', zero=True)
    land += route.get('altitude_km', 0)
    embark = rules.get('river_embark_days', 1)
    if type(embark) is not int or embark < 0:
        raise ValueError('Invalid river embark days')
    flows = {segment['flow'] for segment in quoted}
    speed_values = {segment['speed_km_per_day'] for segment in quoted}
    leg.update(river_segments=quoted,
               flow=next(iter(flows)) if len(flows) == 1 else 'mixed',
               speed_km_per_day=next(iter(speed_values)) if len(speed_values) == 1 else None,
               land_access_days=ceil(land / plain_speed), water_days=ceil(water_time), embark_days=embark)
    leg['days'] = max(1, leg['land_access_days'] + leg['water_days'] + embark)
    return leg


def _base_leg(data, route, source, target, departure_month):
    """Return a directional, deterministic time quote from an immutable leg.

    Quotes contain ``base_days`` (this route's plain-road time) and a nullable
    ``hazard`` description. A forbidden directed leg is an error rather than a
    quote that may accidentally be enqueued.

    Land special times multiply the integer plain-road baseline, so a10-day
    plain leg is20 days in the dry Ziwu season and40 in its rainy season.
    River flow changes surveyed reach speed; it never uses sea weather rules.
    Sea wind changes sailing speed only; land access and embark time remain.
    All sea legs of a single march are merged into one storm by the runtime.
    """
    if type(departure_month) is not int or not 1 <= departure_month <= 12:
        raise ValueError('Departure month must be an integer from1 to12')
    if not route_allowed(data, route, source, target):
        raise ValueError('Route does not permit this direction')
    policy = data['travel_hazards']
    leg = _json_numbers(route)
    leg.update({'from': source, 'to': target})
    plain_speed = data['travel_rules']['speeds']['plain']
    leg['base_days'] = max(1, ceil((route['distance_km'] + route.get('altitude_km', 0)) / plain_speed))
    leg['hazard'] = None
    if route['mode'] == 'land':
        yinping = policy.get('yinping', {})
        if (source, target) == (yinping.get('from', 'yinping'), yinping.get('to', 'shujun')):
            numerator = yinping.get('survival_numerator', 1)
            denominator = yinping.get('survival_denominator', 3)
            # Validate even when the army happens to have zero soldiers.
            allocate_survivors([], numerator, denominator)
            leg['days'] = leg['base_days'] * yinping.get('time_multiplier', 2)
            leg['hazard'] = _fixed_hazard('yinping', '阴平险道：全军最终余三分之一',
                numerator, denominator, month=departure_month)
            return leg
        ziwu = policy.get('ziwu', {})
        endpoints = {ziwu.get('from', 'hanzhong'), ziwu.get('to', 'jingzhao')}
        # The explicit marker disambiguates future alternate Hanzhong-Changan
        # roads; current hazard catalogs contain only the new Ziwu connection.
        if {source, target} == endpoints and route.get('special', 'ziwu') == 'ziwu':
            rainy = departure_month in ziwu.get('rain_months', [7, 8, 9])
            loss = ziwu.get('rain_loss_percent', 50) if rainy else ziwu.get('dry_loss_percent', 20)
            allocate_survivors([], 100 - loss, 100)
            multiplier = ziwu.get('rain_time_multiplier', 4) if rainy else ziwu.get('dry_time_multiplier', 2)
            leg['days'] = leg['base_days'] * multiplier
            leg['hazard'] = _fixed_hazard('ziwu_rain' if rainy else 'ziwu_dry',
                '子午谷暴雨：减员50%' if rainy else '子午谷险道：减员20%',
                100 - loss, 100, month=departure_month,
                season='rainy' if rainy else 'dry')
        return leg
    if route['mode'] == 'river':
        return _river_leg(data['travel_rules'], route, leg, source, plain_speed)
    if route['mode'] != 'sea':
        return leg
    monsoon, season, vector, season_label = _monsoon(policy, departure_month)
    if season is None:
        # April transition preserves the existing calm-sea sailing estimate.
        return leg
    (lon1, lat1), (lon2, lat2) = (data['city_coordinates'][key] for key in (source, target))
    east = (lon2 - lon1) * cos(radians((lat1 + lat2) / 2))
    north = lat2 - lat1
    dot = east * vector[0] + north * vector[1]
    # Perpendicular/zero-length edge goes into the slower case; this is a
    # two-state game rule rather than an unimplemented crosswind forecast.
    following = dot > 0
    speed = (plain_speed * monsoon.get('tailwind_speed_multiplier', 4) if following
             else plain_speed / monsoon.get('headwind_speed_divisor', 4))
    access_days = ceil((route.get('land_km', 0) + route.get('altitude_km', 0)) / plain_speed)
    water_days = ceil(route.get('sea_km', route['distance_km']) / speed)
    embark_days = data['travel_rules'].get('embark_days', 2)
    leg['days'] = max(1, access_days + water_days + embark_days)
    low, high = monsoon.get('storm_loss_percent', [80, 90])
    if type(low) is not int or type(high) is not int or not 0 <= low <= high <= 100:
        raise ValueError('Invalid storm loss range')
    leg['hazard'] = dict(kind='monsoon_storm',
        label=f'{season_label}{"顺风" if following else "逆风"}及暴风雨：全程减员{low}–{high}%',
        season=season, wind='tailwind' if following else 'headwind', month=departure_month,
        loss_percent_min=low, loss_percent_max=high, loss_percent=None,
        survival_numerator=None, survival_denominator=None,
        speed_km_per_day=_json_numbers(speed))
    return leg


def allocate_survivors(troops, numerator, denominator):
    """Distribute floor(total*n/d) survivors proportionally, without new men.

    Remainders use their input order as the stable tie break. This conserves
    the whole army's required integer total rather than losing up to one extra
    man per officer. It does not remove officers or mutate the supplied list.
    """
    if type(numerator) is not int or type(denominator) is not int or denominator <= 0 or not 0 <= numerator <= denominator:
        raise ValueError('Survival ratio must be integers with0<=n<=d andd>0')
    values = list(troops)
    if any(type(value) is not int or value < 0 for value in values):
        raise ValueError('Troop counts must be nonnegative integers')
    result = [value * numerator // denominator for value in values]
    missing = sum(values) * numerator // denominator - sum(result)
    order = sorted(range(len(values)), key=lambda i: (-(values[i] * numerator % denominator), i))
    for index in order[:missing]:
        result[index] += 1
    return result


# Keep the Python reference available for fallback and differential replay.
_python_route_allowed = route_allowed
_python_allocate_survivors = allocate_survivors


def _python_evaluate_leg(data, route, source, target, departure_month):
    leg = _base_leg(data, route, source, target, departure_month)
    # The opt-in local test server uses the Python route engine for both
    # previews and committed paths. Fixed crossings and transfers keep their cost.
    speed = data.get('_test_speed', 100)
    if speed != 100:
        def scaled(days):
            return (days*100 + speed-1)//speed
        fixed = route.get('bridge_days', 0) + route.get('transfer_days', 0)
        if leg['mode'] == 'river':
            leg['water_days'] = scaled(leg['water_days'])
            leg['land_access_days'] = scaled(leg['land_access_days'])
            leg['days'] = leg['water_days'] + leg['land_access_days'] + leg['embark_days']
            for reach in leg['river_segments']:
                reach['speed_km_per_day'] = _json_numbers(reach['speed_km_per_day']*speed/100)
            if leg.get('speed_km_per_day'):
                leg['speed_km_per_day'] = _json_numbers(leg['speed_km_per_day']*speed/100)
        elif leg['mode'] == 'sea':
            rules = data['travel_rules']
            access = ceil((leg.get('land_km',0) + leg.get('altitude_km',0))/rules['speeds']['plain'])
            charge = access + rules.get('embark_days',2)
            if not leg['hazard']:
                charge += fixed + route.get('inland_days', [0])[0]
            leg['days'] = charge + scaled(max(0,leg['days']-charge))
            if leg['hazard']:
                leg['hazard']['speed_km_per_day'] = _json_numbers(leg['hazard']['speed_km_per_day']*speed/100)
        elif leg['mode'] == 'land':
            charge = 0 if leg['hazard'] else fixed
            leg['days'] = charge + scaled(max(1,leg['days']-charge))
            if 'plateau' in leg:
                from .plateau_march import estimate
                leg['plateau']['estimates'][source] = estimate(leg['id'],source,leg['days'])
    # Calm sea and regular roads keep the already charged catalog days.
    recomputed = route['mode'] == 'river' or leg['hazard'] is not None
    if recomputed:
        leg['days'] += route.get('bridge_days', 0) + route.get('transfer_days', 0)
    if 'inland_days' in route:
        days = route['inland_days']
        leg['days'] += days[int(source != route['from'])] - (0 if recomputed else days[0])
    return leg


def route_allowed(data, route, source, target):
    if march_core.enabled():
        return march_core.invoke('allowed', data=data, route=route, source=source, target=target)
    return _python_route_allowed(data, route, source, target)


def evaluate_leg(data, route, source, target, departure_month):
    if march_core.enabled():
        return march_core.invoke('evaluate_leg', data=data, route=route, source=source,
                                 target=target, month=departure_month)
    return _python_evaluate_leg(data, route, source, target, departure_month)


def allocate_survivors(troops, numerator, denominator):
    if march_core.enabled():
        return march_core.invoke('allocate', troops=list(troops), numerator=numerator,
                                 denominator=denominator)
    return _python_allocate_survivors(troops, numerator, denominator)

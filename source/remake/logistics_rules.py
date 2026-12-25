"""Integer logistics profiles for the already quoted physical routes."""
from contextlib import contextmanager
from contextvars import ContextVar
from fractions import Fraction
from functools import lru_cache
from math import ceil
from types import MappingProxyType

from . import grain_units

FIELD = 'logistics_rules_version'
LEGACY = 1
CURRENT = 2
DAY_TICKS = 1_000
RATION_SCALE = 100 * DAY_TICKS
LOSS_SCALE = 10_000 * DAY_TICKS
_stage_plans = ContextVar('read_only_stage_plans', default=None)
_quote_profiles = ContextVar('cargo_quote_profiles', default=None)
MARCH_SUPPLY_PERCENT = MappingProxyType({
    'plain': 125, 'mountain': 150, 'desert': 150,
    'river_downstream': 105, 'river_still': 110, 'river_upstream': 115,
    'sea': 110, 'embark': 110, 'node_wait': 100,
})
CARGO_GRAIN_LOSS_BPS = MappingProxyType({
    'plain': 50, 'mountain': 100, 'desert': 150,
    'river_downstream': 10, 'river_still': 15, 'river_upstream': 20,
    'sea': 20, 'embark': 0, 'node_wait': 0,
})


def version(state):
    return getattr(state, 'extension', {}).get(FIELD, LEGACY)


def validate(state):
    if FIELD in state.extension and (type(state.extension[FIELD]) is not int
            or state.extension[FIELD] != CURRENT or not grain_units.current_rations()):
        raise ValueError('Logistics rules version')


def ceil_div(numerator, divisor):
    return -(-numerator // divisor)


def _share(days, parts):
    """Partition the existing quoted days in the order travelled.

    Quantize cumulative boundaries, never independently round each reach to a
    whole day. The last boundary is exact even for reversed mixed waterways.
    """
    whole = days * DAY_TICKS
    if not whole:
        return []
    total = sum(weight for _, weight in parts)
    edges = []
    accumulated = previous = 0
    for kind, weight in parts:
        accumulated += weight
        boundary = (whole * accumulated) // total
        if boundary > previous:
            edges.append((kind, boundary - previous))
        previous = boundary
    return edges


@lru_cache(maxsize=2048)
def _river_shares(days, segments):
    return tuple(_share(days, [(mode, Fraction(str(distance)) / Fraction(str(speed)))
                               for mode, distance, speed in segments]))


@lru_cache(maxsize=2048)
def _daily_cargo_weights(parts, start, days):
    # Integrate the intersection of each physical segment and the requested
    # days once. A day spanning several segments receives each contribution.
    weights = [0] * days
    first, stop = start * DAY_TICKS, (start + days) * DAY_TICKS
    position = 0
    for mode, ticks in parts:
        end = position + ticks
        cursor = max(position, first)
        limit = min(end, stop)
        while cursor < limit:
            day = (cursor - first) // DAY_TICKS
            boundary = min(limit, first + (day + 1) * DAY_TICKS)
            weights[day] += (boundary - cursor) * CARGO_GRAIN_LOSS_BPS[mode]
            cursor = boundary
        position = end
        if position >= stop:
            break
    return tuple(weights)


def _land_access(leg, days, reverse):
    geometry = leg.get('timing_geometry', {}).get('parts', ())
    if not geometry:
        return days * DAY_TICKS, 0
    parts = list(reversed(geometry)) if reverse else geometry
    indexes = [i for i, part in enumerate(parts) if part['mode'] != 'land']
    if not indexes:
        return days * DAY_TICKS, 0
    return _split_access(days, tuple(part['length_px'] for part in parts[:indexes[0]]),
                         tuple(part['length_px'] for part in parts[indexes[-1] + 1:]))


@lru_cache(maxsize=2048)
def _split_access(days, before, after):
    leading = sum(Fraction(str(length)) for length in before)
    trailing = sum(Fraction(str(length)) for length in after)
    total = (leading + trailing)
    start = int(days * DAY_TICKS * leading / total) if total else days * DAY_TICKS
    return start, days * DAY_TICKS - start


def leg_parts(leg, rules=None, *, locations=False):
    """Return (mode, fractional-day ticks) for a directional, immutable leg."""
    days = leg['days']
    if leg['mode'] == 'land':
        part = (leg.get('terrain', 'plain'), days * DAY_TICKS)
        return [(*part, 'road')] if locations else [part]
    rules = rules or {}
    plain_speed = rules.get('speeds', {}).get('plain', 30)
    authored = leg.get('id', '').rsplit(':', 3)[-3:-1]
    reverse = authored == [leg.get('to'), leg.get('from')]
    land = leg.get('land_access_days', ceil((leg.get('land_km', 0) + leg.get('altitude_km', 0)) / plain_speed))
    land += leg.get('bridge_days', 0)
    embark = leg.get('embark_days', rules.get('embark_days', 2)) + leg.get('transfer_days', 0)
    if leg['mode'] == 'river':
        water = leg['water_days']
        reaches = leg['river_segments']
        if reverse:
            reaches = reversed(reaches)
        segments = tuple((('river_' + reach['flow'], reach.get('reach_id')) if locations else 'river_' + reach['flow'],
                          reach['distance_km'], reach['speed_km_per_day']) for reach in reaches)
        water_parts = _river_shares(water, segments)
    else:
        # Calm sea quotes retain the calibrated days from the catalog.
        # A monsoon changes that total at departure, while access and embark
        # still use their original settings.
        land = min(land, days)
        embark = min(embark, days - land)
        out, back = leg['inland_stages'][int(reverse)] if 'inland_stages' in leg else (0, 0)
        water = days - land - embark - out - back
        # Wind applies only at sea. Account for river approaches as river
        # travel, in the order the army actually traverses them.
        water_parts = [((mode, place) if locations else mode, duration * DAY_TICKS)
                       for mode, place, duration in (('river_downstream', 'outlet', out),
                                                     ('sea', 'sea', water),
                                                     ('river_upstream', 'inlet', back))
                       if duration]
    start, end = _land_access(leg, land, reverse)
    if locations:
        water_parts = [(mode, ticks, place) for (mode, place), ticks in water_parts]
        return [(mode, ticks, place) for mode, ticks, place in [
            ('plain', start, 'leading'), ('embark', embark*DAY_TICKS, 'embark'),
            *water_parts, ('plain', end, 'trailing'),
        ] if ticks]
    return [(kind, ticks) for kind, ticks in [
        ('plain', start), ('embark', embark * DAY_TICKS), *water_parts, ('plain', end)
    ] if ticks]


def located_parts(leg, rules, stages):
    """Retain the directed leg during one batch of capacity and cargo quotes."""
    if stages is None:
        return leg_parts(leg, rules, locations=True)
    key = id(leg)
    if key not in stages:
        stages[key] = leg, leg_parts(leg, rules, locations=True)
    return stages[key][1]


def plan(quote, rules=None):
    plans = _stage_plans.get()
    if plans is None:
        return _build_plan(quote, rules)
    key = id(quote), id(rules)
    if key not in plans:
        plans[key] = quote, rules, _build_plan(quote, rules)
    return plans[key][2].copy()


def _build_plan(quote, rules):
    if not quote.get('routes'):
        return [('node_wait', quote['days'] * DAY_TICKS)]
    plans = _stage_plans.get()
    if plans is None:
        parts = [part for leg in quote['routes'] for part in leg_parts(leg, rules)]
    else:
        parts = []
        for leg in quote['routes']:
            key = 'leg', id(leg), id(rules)
            if key not in plans:
                plans[key] = leg, rules, leg_parts(leg, rules)
            parts.extend(plans[key][2])
    if sum(ticks for _, ticks in parts) != quote['days'] * DAY_TICKS:
        raise ValueError('Logistics stages must cover the quoted days')
    return parts


def time_by_mode(parts, start=0, days=None):
    beginning = start * DAY_TICKS
    ending = None if days is None else beginning + days * DAY_TICKS
    offset = 0
    totals = {}
    for mode, ticks in parts:
        overlap = offset + ticks if ending is None else min(offset + ticks, ending)
        covered = overlap - max(offset, beginning)
        if covered > 0:
            totals[mode] = totals.get(mode, 0) + covered
        offset += ticks
        if ending is not None and offset >= ending:
            break
    return totals


def weight(parts, start=0, days=None, *, rates=MARCH_SUPPLY_PERCENT):
    return sum(rates[mode] * ticks for mode, ticks in time_by_mode(parts, start, days).items())


def charge(units, parts, start, days):
    return units * weight(parts, start, days)


def reverse_prefix(parts, travelled_days):
    """Retrace the part already sailed or walked, without opening reverse orders."""
    left = travelled_days * DAY_TICKS
    traversed = []
    reverse = {'river_downstream': 'river_upstream', 'river_upstream': 'river_downstream'}
    for mode, ticks in parts:
        if not left:
            break
        used = min(left, ticks)
        traversed.append([reverse.get(mode, mode), used])
        left -= used
    return list(reversed(traversed))


@contextmanager
def reuse_cargo_profiles(profiles):
    token = _quote_profiles.set(profiles)
    window = _stage_plans.set({} if profiles is not None else None)
    try:
        yield
    finally:
        _stage_plans.reset(window)
        _quote_profiles.reset(token)


def estimate_cargo(grain, parts, days, *, start=0, remainder=0, rates=CARGO_GRAIN_LOSS_BPS):
    turn_weights = range(start, start + days)
    cache = _quote_profiles.get()
    weights = None
    if cache is not None and rates is CARGO_GRAIN_LOSS_BPS:
        key = tuple(tuple(part) for part in parts), start, days
        weights = cache.get(key)
        if weights is None:
            weights = _daily_cargo_weights(*key)
            cache[key] = weights
    if weights is None:
        weights = (_daily_cargo_weights(tuple(map(tuple, parts)), start, days) if rates is CARGO_GRAIN_LOSS_BPS
                   else (weight(parts, day, 1, rates=rates) for day in turn_weights))
    if rates is CARGO_GRAIN_LOSS_BPS:
        return _project_cargo(grain, remainder, weights)
    return _apply_weights(grain, remainder, weights)


@lru_cache(maxsize=4096)
def _project_cargo(grain, remainder, weights):
    return _apply_weights(grain, remainder, weights)


def _apply_weights(grain, remainder, weights):
    # Same capped quotient and carried remainder as cargo_loss, one day at
    # a time. Do not combine days or drop the remainder when the hold empties.
    scale = LOSS_SCALE
    for weighted_bps in weights:
        lost, remainder = divmod(grain * weighted_bps + remainder, scale)
        grain = grain - lost if lost < grain else 0
    return grain, remainder


def minimum_shipment(need, room, delivered):
    """First gross load meeting need, or the entire hold when that falls short."""
    if not need or not room:
        return 0, 0
    high, high_net = room, delivered(room)
    if high_net < need or need == room:
        return high, high_net
    low = need
    # Losses are close to proportional, but each day's integer rounding matters.
    # Try the proportional load and its neighbour, then bisect any remaining range.
    guess = min(room, ceil_div(need * room, high_net))
    value = high_net if guess == room else delivered(guess)
    if value >= need:
        if guess == low:
            return guess, value
        previous = delivered(guess - 1)
        if previous < need:
            return guess, value
        high, high_net = guess - 1, previous
    else:
        low = guess + 1
        value = high_net if low == room else delivered(low)
        if value >= need:
            return low, value
        low += 1
    while low < high:
        middle = (low + high) // 2
        value = delivered(middle)
        if value >= need:
            high, high_net = middle, value
        else:
            low = middle + 1
    return high, high_net


def cargo_loss(grain, weighted_bps, remainder):
    lost, remainder = divmod(grain * weighted_bps + remainder, LOSS_SCALE)
    return min(grain, lost), remainder

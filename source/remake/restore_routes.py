"""Precompute native route answers for the existing save validators."""
from contextlib import contextmanager
from contextvars import ContextVar

from . import ai_core, march_core, route_hazards
from .route_network import variants


_active = ContextVar('restore_route_checks', default=None)
_MAX_CHECKS = 32768


def _collect(data, state):
    from .logistics import RULES

    marches = state.extension['travel']['marches']
    convoys = state.extension['logistics']['convoys']
    if (not isinstance(marches, list) or len(marches) > 1000
            or not isinstance(convoys, list) or len(convoys) > len(state.cities)):
        return {}
    if not marches and not convoys:
        return {}

    routes = data['travel_routes']
    exploration = data.get('exploration_routes', [])
    current = {route['id']: route for route in variants(routes)}
    current.update((route['id'], route) for route in exploration)
    historical = {route['id']: route for route in variants(routes + exploration)}
    checks = {}

    def collect_journey(journey, lookup):
        quote = journey['quote']
        path, legs = quote['path'], quote['routes']
        month = journey['departure_month']
        if (not isinstance(path, list) or not isinstance(legs, list)
                or len(path) != len(legs) + 1 or len(path) > len(state.cities)
                or type(month) is not int or not 1 <= month <= 12):
            raise ValueError('Invalid route batch input')
        for source, target, saved_leg in zip(path, path[1:], legs):
            if type(source) is not str or type(target) is not str:
                raise ValueError('Invalid route batch endpoint')
            route = lookup[saved_leg['id']]
            checks.setdefault((id(route), source, target, month), route)
            if len(checks) > _MAX_CHECKS:
                raise ValueError('Too many route checks for one batch')

    for march in marches:
        collect_journey(march, current)
        history = march['history']
        if not isinstance(history, list) or len(history) > 16:
            return {}
        for journey in history:
            collect_journey(journey, historical)
    for convoy in convoys:
        journeys = convoy['journeys']
        if not isinstance(journeys, list) or len(journeys) > RULES['max_journeys']:
            return {}
        for journey in journeys:
            collect_journey(journey, historical)
    return checks


class _RouteChecks:
    def __init__(self, data, checks, legs):
        self.data = data
        self.directions = {key[:3]: leg is not None for key, leg in zip(checks, legs)}
        self.legs = dict(zip(checks, legs))

    def allowed(self, data, route, source, target):
        if data is self.data and type(source) is str and type(target) is str:
            result = self.directions.get((id(route), source, target))
            if result is not None:
                return result
        return route_hazards.route_allowed(data, route, source, target)

    def evaluate(self, data, route, source, target, month):
        if (data is self.data and type(source) is str and type(target) is str
                and type(month) is int):
            result = self.legs.get((id(route), source, target, month))
            if result is not None:
                return result
        return route_hazards.evaluate_leg(data, route, source, target, month)


def _prepare(data, state):
    if not ai_core.enabled():
        return None
    checks = _collect(data, state)
    if not checks:
        return None

    routes, indices, requests = [], {}, []
    for (identity, source, target, month), route in checks.items():
        if identity not in indices:
            indices[identity] = len(routes)
            routes.append(route)
        requests.append((indices[identity], source, target, month))
    legs = ai_core.invoke('restore_route_legs', data=data, routes=routes, checks=requests)
    if (not isinstance(legs, list) or len(legs) != len(checks)
            or any(leg is not None and not isinstance(leg, dict) for leg in legs)):
        raise ValueError('Invalid native route batch reply')
    return _RouteChecks(data, checks, legs)


@contextmanager
def validating_load(data, state):
    try:
        checks = _prepare(data, state)
    except (KeyError, TypeError, AttributeError, ValueError, OverflowError, RecursionError,
            march_core.CoreUnavailable):
        # Malformed saves and older native libraries still go through every
        # original validation and retain the original error behavior.
        checks = None
    token = _active.set(checks)
    try:
        yield
    finally:
        _active.reset(token)


def validators(data):
    checks = _active.get()
    if checks is not None and checks.data is data:
        return checks.allowed, checks.evaluate
    return route_hazards.route_allowed, route_hazards.evaluate_leg


def before_luzon_landing(leg):
    # Recreate only the old west-coast tariff, with the already selected wind.
    if leg.get('id') != 'yizhou:luzon:sea' or leg.get('geo') != [[120.29, 24.1], [121.59, 18.38]]:
        return leg
    from math import ceil
    old = dict(leg, geo=[[120.29, 24.1], [120.77, 18.56]], distance_km=838.6,
               land_km=149.2, sea_km=689.4, days=19)
    if 'base_days' in leg:
        old['base_days'] = ceil(old['distance_km'] / 30)
    if leg.get('hazard'):
        speed = leg['hazard']['speed_km_per_day']
        old['days'] = (ceil(old['land_km'] / 30) + ceil(old['sea_km'] / speed)
                       + 2 + leg['transfer_days'] + leg['bridge_days'])
    return old


def _restore_envoys(data):
    # Reverse the two compiled chronology rows in the private digest candidate.
    # Never mutate the running roster or restore old ages into a player's save.
    from .southern_mission import ENVOYS
    before = dict(zip(ENVOYS, (212, 208)))
    start = [251, 1]
    added = 0
    for row in data.get('people', ()):
        pid = row['person_id']
        if pid not in before:
            continue
        for item in (row, row['chronology_design']):
            item.update(birth_year=before[pid], service_year=start[0])
        design = row['chronology_design']
        note = design['basis'].replace('本作依呂岱平交州後遣使的記載，推定227年起出使、230年十二月歸隊',
                                       '本作設定244年出使、251年歸隊')
        design.update(basis=note, mission_departure_year=244)
        era = data['era_assignments'][pid]
        era['reason'] = era['placement_review']['note'] = note
        plan = era['appearance_plan']
        if era['status'] == 'serving':
            added += 1
        if era['status'] != 'dead':
            era.update(status='future', faction=None,
                       year_state='not_born' if data['start_year'] < before[pid] else 'not_appeared')
            plan.update(status='future', faction='wu')
            data['appearance_windows'][pid] = [dict(start=start, end=plan['end'], city=plan['city'],
                                                      resolve_death_year=True, faction='wu')]
        plan.pop('mission_departure_year')  # The original writer appended this after faction.
        plan.update(start=start, mission_departure_year=244)
    if added:
        data['initial_officers'] = [r for r in data['initial_officers'] if r['person_id'] not in before]
        next(f for f in data['factions'] if f['id'] == 'wu')['initial_officers'] -= added
        for key in ('initial_serving', 'planned_serving'):
            data['coverage'][key] -= added
        for key in ('coverage', 'placement_completion'):
            data[key]['future_plans'] += added


def restore_map_221(data):
    if data['travel_rules'].get('geometry_sha256') != '740af3d7b8ec000b458dd30f630249372ca810a6a82419d4d9553b0a17da9888':
        return False
    # A custom scenario can share the route geometry without the two mission
    # assignments. It cannot be an exact predecessor of this compiled edition.
    from .southern_mission import ENVOYS
    if not all(pid in data.get('era_assignments', {}) for pid in ENVOYS):
        return False
    _restore_envoys(data)
    for field in ('travel_routes', 'sea_routes'):
        data[field] = [before_luzon_landing(row) for row in data[field]]
    data['travel_rules']['geometry_sha256'] = '1fa4bae8fc10ae4ae7540795fed614eacb6c1f2391a145eb43f14f861ba0111c'
    return True


def pre_passage_leg(leg):
    """Reconstruct the exact pre-2.11 order, including any bypass variants."""
    if leg.get('maritime') or 'bridge_days' not in leg or 'transfer_days' not in leg:
        return leg
    old = dict(leg)
    old['days'] -= old.pop('bridge_days') + old.pop('transfer_days')
    if 'transit_variants' in old:
        old['transit_variants'] = [pre_passage_leg(child) for child in old['transit_variants']]
    return old


# The first Map 2.11 preview (ad2e67f4) used a different coastal survey
# for these three legs and one fewer bridge beside Lake Tai.
_PREVIOUS_SEA = {
    'jianan:nanhai:sea': (1267.3, 962.5),
    'jianan:hepu:sea': (2056.9, 1804.2),
    'jianan:jiaozhi:sea': (2210.6, 1934.3),
}


def before_qiantang(leg):
    from math import ceil
    if leg.get('id') == 'kuaiji:wujun:land' and leg.get('bridge_days') == 2:
        return dict(leg, bridge_days=1, days=leg['days']-1)
    if leg.get('id') not in _PREVIOUS_SEA or not leg.get('maritime'):
        return leg
    distance, sea = _PREVIOUS_SEA[leg['id']]
    parts = list(leg['timing_geometry']['parts'])
    parts[3:7] = [dict(mode='sea', length_px=length, chord_px=chord, shape_ratio=ratio)
                  for length, chord, ratio in (
                      (67.917702,65.115282,1.043037823), (138.603622,108.406642,1.278552858),
                      (153.748169,124.338248,1.23653157), (85.81163,82.219219,1.043693081))]
    result = dict(leg, distance_km=distance, sea_km=sea, timing_geometry=dict(leg['timing_geometry'], parts=parts))
    if 'base_days' in leg:
        result['base_days'] = ceil(distance/30)
    if leg.get('hazard'):
        speed = leg['hazard']['speed_km_per_day']
        result['days'] += ceil(sea/speed)-ceil(leg['sea_km']/speed)
    return result


def before_huai(leg):
    """Restore the old paid geometry, including child legs and seasonal sailing."""
    from math import ceil
    from . import map_211_legacy as prior
    key = leg.get('id')
    if key in prior.BRIDGES and 'bridge_days' in leg:
        count = prior.BRIDGES[key]
        leg = dict(leg, bridge_days=count, days=leg['days']+count-leg['bridge_days'])
    if 'transit_variants' in leg:
        leg = dict(leg, transit_variants=[before_huai(v) for v in leg['transit_variants']])
    if key not in prior.SEA or not leg.get('maritime'):
        return leg
    distance, sea = prior.SEA[key]
    start = 9 if key.startswith('xindu:') else 4
    parts = list(leg['timing_geometry']['parts'])
    parts[start:start+3] = prior.SURVEY
    speed = (leg.get('hazard') or {}).get('speed_km_per_day', 70)
    old = dict(leg, distance_km=distance, sea_km=sea,
               days=leg['days'] + ceil(sea/speed)-ceil(leg['sea_km']/speed),
               timing_geometry=dict(leg['timing_geometry'], parts=parts))
    if 'draw' in leg:
        old['draw'] = list(leg['draw'])
        old['draw'][start:start+3] = [dict(mode='sea',points=p) for p in prior.CHANNEL]
    if 'base_days' in leg:
        old['base_days'] = ceil(distance/30)
    return old


def before_coast(leg):
    """Undo only the bridge counts measured on the new water grid."""
    from .map_212_legacy import BRIDGES
    key = leg.get('id')
    if key in BRIDGES and 'bridge_days' in leg:
        count = BRIDGES[key]
        leg = dict(leg, bridge_days=count, days=leg['days']+count-leg['bridge_days'])
    if 'transit_variants' in leg:
        leg = dict(leg, transit_variants=[before_coast(v) for v in leg['transit_variants']])
    return leg


def restore_controls(data, prior):
    controls = [(k, prior.REPLACE.get(k,v)) for k,v in data['transit_control'].items()
                if k not in prior.REMOVE]
    for i,k,v in prior.INSERT:
        controls.insert(i,(k,v))
    data['transit_control'] = dict(controls)


def restore_map_212(data):
    from . import map_212_legacy as prior
    # The four additional control records distinguish the two surveys with
    # identical journey geometry. A 2.12 catalog may itself load older saves.
    if not all(k in data['transit_control'] for k in prior.REMOVE):
        return False
    for field in ('travel_routes','sea_routes','river_routes','exploration_routes'):
        data[field] = [before_coast(r) for r in data[field]]
    restore_controls(data, prior)
    return True


def restore_map_211(data):
    """Only used to reproduce exact predecessor hashes for imported saves."""
    from . import map_211_legacy as prior
    for field in ('travel_routes','sea_routes','river_routes'):
        data[field] = [before_huai(r) for r in data[field] if r['id'] not in prior.EXTRA]
    restore_controls(data, prior)
    data['travel_rules']['geometry_sha256'] = prior.PREVIOUS


def departure_quote(expected, stored):
    # An army already in transit retains its original paid order. Reject
    # partial discounts, edited legs and legacy tariffs on newly charted links.
    if expected == stored:
        return expected
    from .map_211_legacy import EXTRA
    west = before_luzon_landing(expected)
    if west == stored:
        return stored
    coast = before_coast(west)
    if coast == stored:
        return stored
    if expected.get('id') in EXTRA:
        return expected
    previous = before_huai(coast)
    if previous == stored:
        return stored
    if 'bridge_days' not in stored and 'transfer_days' not in stored:
        return pre_passage_leg(previous)
    if before_qiantang(previous) == stored:
        return stored
    return expected

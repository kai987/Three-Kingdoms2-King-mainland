"""Live, integer-only disaster prices. Snapshots belong to one read pass."""
from math import isqrt

from .disaster_area import DISTRICTS

FIELD = 'disaster_cost_version'
VERSION = 1
PREVENTION = (25, 26, 27, 28)
RESTORATION = (26, 28, 30, 32, 34)
SCALE = {'normal': 0, 'large': 30, 'giant': 60}


def enabled(state):
    return state.extension.get('facilities', {}).get(FIELD) == VERSION


def valid(state, version):
    from . import seismic_belts
    return type(version) is int and version == VERSION and seismic_belts.coastal(state)


def district_cells(data, key, state=None):
    # The map stays on its opening geography even when the city is promoted.
    opening = data['start_year'] * 100 + data['start_month']
    deducted = 0
    if data.get('diannong_seats') and key in ('piling','xiangcheng','yingchuan','wujun','danyang','wuxing'):
        from .diannong_data import AREAS, HOSTS, SHAPES
        for seat, shape in SHAPES[opening].items():
            if key == seat:
                return AREAS[shape][1]
            if key == HOSTS[shape] and seat in (state.cities if state else data['active_cities']):
                deducted = AREAS[shape][1]
    changes = DISTRICTS.get(key, ())
    return next((size for date, size in changes if date <= opening), changes[-1][1] if changes else 0) - deducted


def _percent(loss, total):
    return (max(0, loss) * 100 + total - 1) // total if total else 0


def _district(game, state, key):
    from . import city_economy, epidemics, regional_hazards, seismic_damage, seismic_recovery
    data = game.catalog.data
    row = state.extension['city_development']['cities'][key]
    people = row['population']
    baseline = row['baseline']['land']
    waiting = seismic_recovery.sites(state).get(key, {}).get('waiting', 0)
    # Damage indicators overlap. Estimate the footprint from the largest
    # share, never sum multiple observations of the same destroyed fields.
    crop = regional_hazards.crop_percent(state, key, (state.year, state.month))
    coverage = min(100, max(crop, _percent(baseline - row['land'], baseline),
                            state.extension['facilities']['cities'][key]['damage'] * 2,
                            seismic_damage.wall_loss(state, key), _percent(waiting, people + waiting)))
    level = max(regional_hazards.current(state).get(key, {}).values(), default=0)
    if outbreak := epidemics.active(state, key):
        level = max(level, (outbreak['level'] + 1) // 2)
    # Residual losses still matter after the bulletin or earthquake expires.
    residual = 3 if coverage > 30 else 2 if coverage > 10 else int(coverage > 0)
    cells = district_cells(data, key, state)
    return dict(population=people, tier=city_economy.tier_at(data, key, state.year, state.month),
                level=min(3, max(level, residual)), coverage=coverage, affected_cells=(cells*coverage+99)//100,
                district_cells=cells, crop=crop)


def district(game, state, key, cache=None):
    if not enabled(state):
        return None
    if cache is None:
        return _district(game, state, key)
    if key not in cache:
        cache[key] = _district(game, state, key)
    return cache[key]


def basis(scope, profile):
    if scope is None:
        return None
    from .city_development import development_skill
    skill = min(100, max(0, development_skill(profile, 'land')))
    rate = 120 - (2 * skill + 2) // 5
    load = (100 + min(180, isqrt(scope['population'] // 5)) + SCALE[scope['tier']]
            + 25 * scope['level'] + min(100, isqrt(25 * scope['affected_cells'])))
    return dict(scope, skill=skill, rate=rate, factor=load * rate)


def fee(base, factor):
    return (base * factor + 5000) // 10000


def relief(people, price):
    return fee(12 + (people + 49)//50, price['factor']) if people else 0


def valid_fee(details, bases):
    factor = details['cost_factor']
    return (type(factor) is int and 8000 <= factor <= 61800 and type(details['gold']) is int
            and any(fee(base, factor) == details['gold'] for base in bases))

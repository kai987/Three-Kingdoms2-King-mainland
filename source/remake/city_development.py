"""Source-based cultivation, industry and population development.

Original integer development/tax/low-governance calculations are retained.
Opening metrics, monthly relative production and disaster links are explicit
remake adaptations; see docs/city-development-rules.md. Reads never initialize
the extension, debit stocks, or advance the campaign random generator.
"""
from .view_transport import copy_json
from copy import deepcopy
from hashlib import sha256

from . import agriculture, farmland, capital_openings, command_books, commandery_population, grain_units, large_city_population
from . import ordinary_population_north, ordinary_population_southeast
from . import ordinary_population_southwest, ordinary_population_west
from . import disaster_costs, economy_rules, winter_climate, epidemic_effects, epidemics, seismic_belts
from .city_economy import climate_production, monthly_income, opening_development, tier_at, town_level
from .errors import GameError
from .officers import ref_sort_key

LEGACY_SCHEMA = 'tk2-city-development-v1'
PREVIOUS_SCHEMA = 'tk2-city-development-v2'
SEEDED_SCHEMA = 'tk2-city-development-v3'
LUOYANG_SCHEMA = 'tk2-city-development-v4'
GIANT_CITY_SCHEMA = 'tk2-city-development-v5'
CAPITAL_SCHEMA = 'tk2-city-development-v6'
LARGE_CITY_SCHEMA = 'tk2-city-development-v7'
HUNDRED_PLACE_SCHEMA = 'tk2-city-development-v8'
ORDINARY_CITY_SCHEMA = 'tk2-city-development-v9'
COMMANDERY_SCHEMA = 'tk2-city-development-v10'
SCHEMA = 'tk2-city-development-v11'
_ORDINARY_CITY_SCHEMAS = (ORDINARY_CITY_SCHEMA, COMMANDERY_SCHEMA, SCHEMA)
_HUNDRED_PLACE_SCHEMAS = (HUNDRED_PLACE_SCHEMA, *_ORDINARY_CITY_SCHEMAS)
_CAPITAL_OPENING_SCHEMAS = (CAPITAL_SCHEMA, LARGE_CITY_SCHEMA, *_HUNDRED_PLACE_SCHEMAS)
# A JSON integer precision guard, not a population target or gameplay limit.
LIMITS = dict(land=999, industry=999, population=2**53-1, governance=100)
POPULATION_UNIT = 100
_LUOYANG_EARLY_OPENINGS = frozenset(('mainland184-02', 'mainland188-06', 'mainland190-01'))
_LUOYANG_START_POPULATION = capital_openings.LUOYANG_OPENING_POPULATION
_LUOYANG_SEEDED_RANGE = (200_000, 210_000)
# Scenario balance values. The sources document the city's destruction and recovery,
# rather than a series of headcounts. See docs/city-development-rules.md.
_LUOYANG_RECOVERY = (
    ((190, 2), 10_300), ((191, 10), 11_000), ((196, 7), 20_000), ((207, 1), 48_000),
    ((220, 12), 90_000), ((226, 6), 137_000), ((239, 1), 169_000),
    ((249, 1), 183_000), ((263, 5), 200_000),
)
# Gameplay estimates for the other giant cities. The dates follow the sieges and
# changes of capital documented in docs/city-development-rules.md.
_GIANT_CITY_OPENINGS = {
    'wei': (
        ((184, 2), 85_000), ((188, 6), 79_000), ((191, 10), 91_000), ((202, 6), 107_000),
        ((204, 4), 106_000), ((204, 8), 54_000), ((207, 9), 75_000), ((213, 5), 118_000),
        ((219, 7), 137_000), ((221, 7), 132_000), ((238, 1), 120_000), ((263, 5), 127_000),
    ),
    'yingchuan': (
        ((184, 2), 57_000), ((190, 1), 51_000), ((196, 6), 59_000), ((196, 9), 63_000),
        ((200, 1), 93_000), ((207, 9), 117_000), ((219, 7), 142_000), ((221, 7), 133_000),
        ((235, 1), 115_000), ((263, 5), 111_000),
    ),
    'shujun': (
        ((184, 2), 143_000), ((194, 6), 152_000), ((211, 7), 171_000), ((214, 6), 163_000),
        ((221, 4), 188_000), ((227, 2), 193_000), ((234, 2), 196_000), ((249, 1), 201_000),
        ((263, 5), 205_000),
    ),
    'danyang': (
        ((184, 2), 24_000), ((195, 8), 28_000), ((211, 1), 37_000), ((212, 6), 50_000),
        ((219, 7), 65_000), ((221, 7), 64_000), ((229, 9), 72_000), ((238, 1), 104_000),
        ((249, 1), 146_000), ((263, 5), 175_000),
    ),
}
_ORDINARY_CITY_OPENINGS = {
    **ordinary_population_north.OPENINGS,
    **ordinary_population_southeast.OPENINGS,
    **ordinary_population_southwest.OPENINGS,
    **ordinary_population_west.OPENINGS,
}
# Estimates of the seat and nearby settlements. Historical references and
# reasons for each change of scale are in docs/han-wei-commanderies.md.
_ADDITIONAL_CITY_OPENINGS = {
    'guonei': (
        ((184, 2), 32_400), ((197, 7), 34_300), ((202, 6), 32_600),
        ((207, 9), 22_700), ((219, 7), 29_900), ((238, 1), 38_700),
        ((244, 6), 41_300), ((246, 6), 14_600), ((249, 1), 19_200),
        ((263, 5), 27_400),
    ),
    'guangwei': (
        ((193, 12), 12_600), ((196, 6), 11_400), ((207, 9), 13_200),
        ((211, 7), 12_700), ((213, 12), 11_800),
        *_ORDINARY_CITY_OPENINGS['guangwei'],
    ),
    'jingzhao': (
        ((184, 2), 108_600), ((188, 6), 102_700),
        ((190, 1), capital_openings.CHANGAN_POPULATION_BEFORE_RELOCATION),
    ),
    'wuxing': (((266, 12), 31_600),),
}
ACTIONS = dict(develop_land='land', develop_industry='industry', develop_population='population')
DEVELOPMENT_SCALE = 10
DEFAULTS = {tier: dict(land=150*size, industry=150*size,
                       population=50000*size, governance=70)
            for tier, size in (('normal', 1), ('large', 2), ('giant', 3))}
RULES = dict(enabled=True, unrest_enabled=True, ai_enabled=True, ai_gold_floor=100)
_POOL_FIELDS = {'schema', 'cities', 'last_month', 'auto_turns'}
_CITY_FIELDS = {'owner', 'land', 'industry', 'population', 'governance', 'baseline', 'cooldown'}
_CITY_OPTIONAL_FIELDS = {'garrison_spirit', 'population_from_founding'}


def _int(value, low, high):
    return type(value) is int and low <= value <= high


def _month(state):
    return state.year*12 + state.month-1


def _rules(game):
    values = game.catalog.data.get('city_development_rules', {})
    if type(values) is dict and not values:
        return RULES.copy()
    if not isinstance(values, dict) or set(values)-set(RULES):
        raise ValueError('City development rule fields')
    result = dict(RULES, **values)
    if any(type(result[key]) is not bool for key in ('enabled', 'unrest_enabled', 'ai_enabled')):
        raise ValueError('City development boolean rule')
    if not _int(result['ai_gold_floor'], 0, 1000000000):
        raise ValueError('City development AI gold floor')
    return result


def valid_population(value, state=None):
    # Old capped saves retain the remainder of 1,999,999 residents.
    cap = LIMITS['population']
    # V17 deaths are settled per resident. Other population orders retain
    # their hundred-person increments, including on a non-round balance.
    return _int(value, 0, cap) and (value % POPULATION_UNIT in (0, 99, cap % POPULATION_UNIT)
                                   or epidemics.impacts(state))


def _metrics(row, state=None):
    if (not isinstance(row, dict) or set(row) != set(LIMITS)
            or any(not _int(row[key], 0, cap) for key, cap in LIMITS.items())
            or not valid_population(row['population'],state)):
        raise ValueError('City development metrics')


def _dated_population(date, anchors):
    if not anchors[0][0] <= date <= anchors[-1][0]:
        return None
    if date == anchors[-1][0]:
        return anchors[-1][1]
    for ((year, month), population), ((next_year, next_month), next_population) in zip(anchors, anchors[1:]):
        if date <= (next_year, next_month):
            start, end = year*12 + month, next_year*12 + next_month
            elapsed = date[0]*12 + date[1] - start
            gain = (next_population-population)*elapsed//((end-start)*POPULATION_UNIT)
            return population + gain*POPULATION_UNIT


def _bounded_opening_population(date, anchors):
    date = min(max(date, anchors[0][0]), anchors[-1][0])
    population = _dated_population(date, anchors)
    # A fixed hundred-place adjustment keeps the same estimate across campaigns.
    return population + POPULATION_UNIT if population % 1000 == 0 else population


def _luoyang_opening(scenario, date, seed, schema):
    if scenario in _LUOYANG_EARLY_OPENINGS:
        if schema != SEEDED_SCHEMA:
            return _LUOYANG_START_POPULATION
        # Reproduce the opening draw when validating a v3 save.
        lower, upper = _LUOYANG_SEEDED_RANGE
        entropy = sha256(f'luoyang-opening:{scenario}:{seed}'.encode()).digest()
        choices = (upper-lower)//POPULATION_UNIT + 1
        return lower + int.from_bytes(entropy, 'big') % choices * POPULATION_UNIT
    opening = _dated_population(date, _LUOYANG_RECOVERY)
    if opening is None or schema == SEEDED_SCHEMA:
        return opening
    # The 190 aftermath anchor equals the remainder after migration and dispersal.
    aftermath = _LUOYANG_RECOVERY[0][1]
    previous_midpoint = sum(_LUOYANG_SEEDED_RANGE)//2
    growth = (opening-aftermath)*_LUOYANG_START_POPULATION
    return aftermath + growth//(previous_midpoint*POPULATION_UNIT)*POPULATION_UNIT


def _commandery_opening_population(data, city_id, date):
    anchors = commandery_population.OPENINGS[city_id]
    retirement = data.get('city_retirements', {}).get(city_id)
    if retirement and 'reopens' in retirement and date >= (retirement['year'], retirement.get('month', 1)):
        date = max(date, tuple(retirement['reopens']))
    # A campaign that predates a new seat uses the founding or reopening
    # estimate for its future baseline as well as for save validation.
    return _bounded_opening_population(date, anchors)


def _population_at_founding(data, city_id):
    founding = data.get('city_foundings', {}).get(city_id)
    if (not founding or city_id in data.get('initial_owners', {})
            or not data.get('id', '').startswith('mainland')
            or 'population' in data.get('initial_city_development', {}).get(city_id, {})):
        return None
    date = founding['year'], founding.get('month', 1)
    start = data['start_year'], data['start_month']
    retirement = data.get('city_retirements', {}).get(city_id)
    if retirement and start >= (retirement['year'], retirement.get('month', 1)):
        if not retirement.get('reopens'):
            return None
        date = max(date, tuple(retirement['reopens']))
    if date <= start:
        return None
    anchors = (commandery_population.OPENINGS.get(city_id)
               or _ADDITIONAL_CITY_OPENINGS.get(city_id)
               or _ORDINARY_CITY_OPENINGS.get(city_id)
               or large_city_population.OPENINGS.get(city_id))
    if not anchors:
        return None
    # Some sites have a first estimate shortly after the founding month.
    return _bounded_opening_population(date, anchors)


def _historical_opening_population(data, city_id, seed, schema):
    scenario = data.get('id', '')
    if not scenario.startswith('mainland'):
        return None
    date = (data['start_year'], data['start_month'])
    giant_schemas = (GIANT_CITY_SCHEMA, *_CAPITAL_OPENING_SCHEMAS)
    if city_id == 'henan' and schema in (SEEDED_SCHEMA, LUOYANG_SCHEMA, *giant_schemas):
        return _luoyang_opening(scenario, date, seed, schema)
    if schema in giant_schemas and city_id in _GIANT_CITY_OPENINGS:
        return _dated_population(date, _GIANT_CITY_OPENINGS[city_id])
    if schema == SCHEMA:
        population = _population_at_founding(data, city_id)
        if population is not None:
            return population
        if city_id in _ADDITIONAL_CITY_OPENINGS:
            return _dated_population(date, _ADDITIONAL_CITY_OPENINGS[city_id])
    if schema in (COMMANDERY_SCHEMA, SCHEMA) and city_id in commandery_population.OPENINGS:
        return _commandery_opening_population(data, city_id, date)
    if schema in _ORDINARY_CITY_SCHEMAS and city_id in _ORDINARY_CITY_OPENINGS:
        population = _dated_population(date, _ORDINARY_CITY_OPENINGS[city_id])
        if population is not None:
            return population
    if schema in (LARGE_CITY_SCHEMA, *_HUNDRED_PLACE_SCHEMAS) and city_id in large_city_population.OPENINGS:
        return _dated_population(date, large_city_population.OPENINGS[city_id])
    return None


def opening_view(catalog, city_id, *, seed=None, schema=SCHEMA):
    row = _opening_view(catalog, city_id, seed=seed, schema=schema)
    if catalog.data.get('diannong_seats'):
        from .diannong import SEATS, population_share
        for child, (parent, *_) in SEATS.items():
            if city_id == child:
                original = _opening_view(catalog, parent, seed=seed, schema=schema)
                row['population'] = population_share(original['population'])
            elif city_id == parent and child in catalog.data['initial_owners']:
                row['population'] -= population_share(row['population'])
    return row


def _opening_view(catalog, city_id, *, seed=None, schema=SCHEMA):
    """Return the opening baseline, with the saved seed for version 3."""
    if not isinstance(city_id, str) or city_id not in catalog.map_cities:
        raise ValueError('Unknown city development opening identity')
    data = catalog.data
    configured = data.get('initial_city_development', {})
    if (not isinstance(configured, dict) or set(configured)-set(catalog.map_cities)):
        raise ValueError('City development opening identities')
    override = configured.get(city_id, {})
    if not isinstance(override, dict) or set(override)-set(LIMITS):
        raise ValueError('City development opening fields')
    tier = tier_at(data, city_id, data['start_year'], data['start_month'])
    row = dict(DEFAULTS[tier])
    if schema != LEGACY_SCHEMA:
        row.update(opening_development(data, city_id, tier))
    capital = capital_openings.opening(data, city_id) if schema in _CAPITAL_OPENING_SCHEMAS else {}
    row.update(override)
    if capital:
        row.update({field: capital[field] for field in LIMITS if field not in override})
    elif 'population' not in override:
        population = _historical_opening_population(data, city_id, seed, schema)
        if population is not None:
            row['population'] = population
    _metrics(row)
    if row['population'] < POPULATION_UNIT:
        raise ValueError('City development opening population must be at least 100')
    scenario = data.get('id', '')
    if schema in _HUNDRED_PLACE_SCHEMAS and row['population'] % 1000 == 0 and scenario.startswith('mainland'):
        # Use campaign and city identities so previews and saves agree without an RNG draw.
        entropy = sha256(f'opening-population:{scenario}:{city_id}'.encode()).digest()
        row['population'] += (entropy[0] % 9 + 1) * POPULATION_UNIT
    return row


def _new_city(game, state, city, schema, *, founded=False):
    opening = opening_view(game.catalog, city.id, seed=state.seed, schema=schema)
    row = dict(owner=city.owner, **opening, baseline=deepcopy(opening), cooldown=0)
    if founded and schema != SCHEMA:
        population = _population_at_founding(game.catalog.data, city.id)
        if population is not None and population != opening['population']:
            row['population'] = population
            row['baseline']['population'] = population
            row['population_from_founding'] = True
    return row


def empty(game, state, *, schema=SCHEMA, foundings=()):
    _rules(game)
    cities = {key: _new_city(game, state, city, schema, founded=key in foundings)
              for key, city in state.cities.items()}
    return dict(schema=schema, cities=cities,
                last_month=_month(state),
                auto_turns={owner: 0 for owner in sorted(game.catalog.factions) if owner != 'neutral'})


def synchronize(game, state, *, foundings=()):
    """Commit-time initialization; conquests retain the developed property."""
    if 'city_development' not in state.extension:
        state.extension['city_development'] = empty(game, state, schema=PREVIOUS_SCHEMA, foundings=foundings)
    pool = state.extension['city_development']
    accounts = state.extension.get('city_revenue', {}).get('cities')
    taxes = state.extension.get('taxation', {}).get('cities')
    if foundings and game.catalog.data.get('diannong_seats'):
        from .diannong import SEATS, population_share
        # Transfer once, before capping hidden households or initializing cropland.
        for key in foundings:
            if key in SEATS and key not in pool['cities']:
                parent = pool['cities'][SEATS[key][0]]
                child = _new_city(game, state, state.cities[key], pool['schema'], founded=True)
                child['population'] = population_share(parent['population'])
                parent['population'] -= child['population']
                if state.extension.get('farmland'):
                    farmland.transfer(game, pool['cities'], key, child)
                pool['cities'][key] = child
    for key, city in state.cities.items():
        if key not in pool['cities']:
            pool['cities'][key] = _new_city(game, state, city, pool['schema'], founded=key in foundings)
        row = pool['cities'][key]
        if accounts is not None and (key not in accounts or accounts[key]['owner'] != city.owner):
            from . import city_revenue
            row['industry'] = 0
            city_revenue.register(state, key)
        if taxes is not None and (key not in taxes or taxes[key]['owner'] != city.owner):
            from . import taxation
            taxation.register(state,city)
        if taxes is not None and 'hidden' in taxes[key]:
            taxes[key]['hidden'] = min(row['population'],taxes[key]['hidden'])
        if state.extension.get('farmland') and 'cropland' not in row:
            farmland.initialize(game,key,row,state)
        if row['owner'] != city.owner:
            row.pop('garrison_spirit', None)
            agriculture.relinquish(state, key)
        row['owner'] = city.owner
    for key in set(pool['cities'])-set(state.cities):
        del pool['cities'][key]
        agriculture.relinquish(state, key)
        if accounts is not None:
            accounts.pop(key, None)
        if taxes is not None:
            taxes.pop(key,None)
    for owner in game.catalog.factions:
        if owner != 'neutral':
            pool['auto_turns'].setdefault(owner, 0)


def _row(game, state, key):
    pool = state.extension.get('city_development')
    return pool['cities'][key] if pool is not None else _new_city(game, state, state.cities[key], PREVIOUS_SCHEMA)


def tax_rate(governance):
    if not _int(governance, 0, 100):
        raise ValueError('City development governance')
    return 50 if governance <= 50 else 60 if governance <= 70 else 70 if governance <= 80 else 80 if governance <= 90 else 90 if governance < 100 else 100


def _legacy_factor(row, field, opening_land, *, min_steps=0):
    current_grain = field == 'land' and grain_units.current_rations()
    unit = 1_000 if current_grain else POPULATION_UNIT
    factor = (4 * 60 + opening_land + 3 * row['land'] if current_grain
              else 60 + row[field] // 3)
    return max(min_steps, row['population'] // unit) * factor * tax_rate(row['governance'])


def _income_rows(game, state, city_id, opening=None):
    if state is None:
        row = opening if opening is not None else opening_view(game.catalog, city_id)
        return row, row
    row = _row(game, state, city_id)
    return row, row['baseline']


def field_workers(game, state, key, population, town, date=None):
    from . import canals, seismic_belts
    available = population if state and state.extension.get('farmland') else economy_rules.effective_population(population,town)
    if state is not None and state.extension.get('strategy_council', {}).get('public_works'):
        from . import public_works
        available = max(0, available - public_works.workers(state, key, date))
    if state is not None and not seismic_belts.seasonal(state):
        return available, 0
    if date is None:
        date = ((state.year,state.month) if state is not None else
                (game.catalog.data['start_year'], game.catalog.data['start_month']))
    assigned = min(available, canals.workers(key, date))
    return available-assigned, assigned


def adjust_income(game, state, city_id, income, *, opening=None, town=None, date=None):
    """Apply the same income formula to a live city or an opening preview."""
    result = dict(income)
    if not _rules(game)['enabled']:
        return result
    row, baseline = _income_rows(game, state, city_id, opening)
    for resource, field in (('gold', 'industry'), ('grain', 'land')):
        if resource not in result:
            continue
        if resource == 'gold' and state and 'city_revenue' in state.extension:
            # Preserve the scenario's capacity at opening, independent of both
            # legacy industry values. A city without a mine can still pay wages.
            heads = row['population']//POPULATION_UNIT
            reference = max(1, baseline['population']//POPULATION_UNIT)
            result['gold'] = (result['gold'] * heads * tax_rate(row['governance']) //
                              (reference * tax_rate(baseline['governance'])))
            continue
        if resource == 'grain' and economy_rules.version(state) == economy_rules.CURRENT:
            town = town_level(game, state, city_id) if town is None else town
            workers, _ = field_workers(game,state,city_id,row['population'],town,date)
            if 'cropland' in row:
                result['grain'] = farmland.potential(game,city_id,row,town,workers,state=state,month=date[1] if date else state.month)*tax_rate(row['governance'])//100
                continue
            result['grain'] = economy_rules.adjusted_grain(result['grain'], workers, town,
                row['land'], baseline['land'], tax_rate(row['governance']), tax_rate(baseline['governance']))
        else:
            numerator = _legacy_factor(row, field, baseline['land'])
            denominator = _legacy_factor(baseline, field, baseline['land'], min_steps=1)
            result[resource] = result[resource] * numerator // denominator
        if resource == 'grain' and state:
            # Legacy saves without a separate pasture/crop output.
            from . import public_works
            result['grain'] = result['grain'] * (100 + public_works.crop_bonus(state, city_id)) // 100
    if 'reserves' in result:
        result['reserves'] = result['reserves'] * row['population'] // baseline['population']
    return result


def agriculture_details(game, state, city_id, town, *, opening=None):
    """Expose the same production factors used by the calculation and upgrades."""
    if economy_rules.version(state) != economy_rules.CURRENT or not _rules(game)['enabled']:
        return None
    row, baseline = _income_rows(game, state, city_id, opening)
    effective, assigned = field_workers(game,state,city_id,row['population'],town)
    initial = (row['population'] if state and state.extension.get('farmland') else
               economy_rules.effective_population(row['population'], town))
    works = initial - effective - assigned
    detail = {'construction_workers': works} if works else {}
    factors = economy_rules.TOWN_AGRICULTURE[town]
    land, reference = economy_rules.land_factors(row['land'], baseline['land'])
    if 'cropland' in row:
        fields = farmland.details(game,state,city_id,row,town,effective)
        need = fields['required_workers']
        return dict(**detail,town=town,population=row['population'],effective_population=min(effective,need),
                    canal_workers=assigned,population_cap=need,population_multiplier=min(effective,need)/max(1,need),
                    town_bonus_percent=factors.grain_bonus_percent,resident_rate_percent=factors.resident_rate_percent,
                    land=row['land'],land_multiplier=1+row['land']//2/1000,
                    land_stage=economy_rules.land_stage(row['land']),tax_rate=tax_rate(row['governance']),fields=fields)
    return dict(**detail, town=town, population=row['population'], effective_population=effective, canal_workers=assigned,
                population_cap=factors.population_cap, population_multiplier=economy_rules.population_multiplier(effective),
                town_bonus_percent=factors.grain_bonus_percent, resident_rate_percent=factors.resident_rate_percent,
                land=row['land'], land_multiplier=land/reference, land_stage=economy_rules.land_stage(row['land']),
                tax_rate=tax_rate(row['governance']))


def _gold_choices(intellect):
    start = 10 if intellect <= 50 else 14 if intellect <= 80 else 18
    return tuple(range(start, start+9, 2))


def development_skill(profile, field):
    politics = getattr(profile, 'politics', profile.intellect)
    if field == 'land':
        return (3 * politics + profile.intellect + 2) // 4
    if field == 'industry':
        return (politics + 3 * profile.intellect + 2) // 4
    return profile.intellect


def _effect(gold, intellect, roll, field, before, governor_bonus_percent=0):
    units = max(1, (gold*intellect//100)*roll//10)
    population = field == 'population'
    if population:
        units = max(1, units//2)
    units = units * (100 + governor_bonus_percent) // 100
    gain = (units * POPULATION_UNIT if population else
            min(5, (units + DEVELOPMENT_SCALE - 1) // DEVELOPMENT_SCALE))
    return min(gain, LIMITS[field]-before)


def _governance_increase(field, gain):
    return 1 + (gain >= (3100 if field == 'population' else 4))


def _profile(game, state, actor):
    return game.person_profile(state, actor) if hasattr(game, 'person_profile') else state.officers[actor].profile


def _governor_bonus_percent(game, state, city, *, absent=None):
    from .treasures import current_governor
    governor = current_governor(game, state, city, away=absent)
    if governor is None:
        return 0
    intellect = _profile(game, state, governor).intellect
    if intellect >= 90:
        return intellect - 79
    if intellect >= 75:
        return 10
    return 5 if intellect >= 60 else 0


def _restoring(state, row):
    return disaster_costs.enabled(state) and row['land'] < row['baseline']['land']


def _quote(game, state, city, actor, kind, owner, governor_bonus_percent, *, absent=None, cost_cache=None, keep=None):
    from .facilities import _ready, _resident
    field = ACTIONS[kind]
    if field == 'industry' and 'city_revenue' in state.extension:
        raise GameError('本局以實際產銷計稅，請前往軍議經營生產或貨市。')
    row = _row(game, state, city.id)
    officer = state.officers.get(actor)
    profile = _profile(game, state, actor) if officer is not None else None
    intellect = profile.intellect if profile else 0
    skill = development_skill(profile, field) if profile else 0
    choices = _gold_choices(intellect)
    # The rounded bonus and the cap preserve the minimum/maximum corners.
    gain_min = _effect(choices[0], skill, 10, field, row[field], governor_bonus_percent)
    gain_max = _effect(choices[-1], skill, 17, field, row[field], governor_bonus_percent)
    extras = {}
    full = row[field] == LIMITS[field]
    if field=='land' and 'cropland' in row:
        room = farmland.limit(game,city.id)-row['land']
        extras = dict(area_min=farmland.reclamation(game,city.id,row,_effect(choices[0],skill,10,field,0,governor_bonus_percent),state),
                      area_max=farmland.reclamation(game,city.id,row,_effect(choices[-1],skill,17,field,0,governor_bonus_percent),state))
        if extras['area_max'] and farmland.clearance(game, state, city.id, row):
            from . import irrigation
            extras['labor_per_km'] = irrigation.LABOR
        full = room==0 and extras['area_max']==0
        gain_min,gain_max = min(room,gain_min),min(room,gain_max)
    governance = row['governance']
    governance_min = min(100, governance + _governance_increase(field, gain_min)) - governance
    governance_max = min(100, governance + _governance_increase(field, gain_max)) - governance
    price = None
    if field == 'land' and profile and _restoring(state, row):
        price = disaster_costs.basis(disaster_costs.district(game, state, city.id, cost_cache), profile)
        choices = tuple(disaster_costs.fee(base, price['factor']) for base in disaster_costs.RESTORATION)
    if keep is None:
        from . import fiscal
        keep = fiscal.floors(state, city)[0]
    reason = ('disabled' if not _rules(game)['enabled'] else
              'city_unavailable' if city.owner != owner or not _ready(state, owner) else
              'actor_unavailable' if not _resident(game, state, city, actor, working=True, healthy=True, absent=absent) else
              'at_capacity' if full and row['governance'] == 100 else
              'command_books' if not command_books.can_spend(state, owner) else
              'gold' if city.gold < choices[-1] else
              'payroll' if city.gold-keep < choices[-1] else None)
    return dict(kind=kind, development=field, actor=actor, **extras, intellect=intellect, skill=skill,
                politics=getattr(profile, 'politics', intellect), governor_bonus_percent=governor_bonus_percent,
                **({'cost_basis': price} if price else {}),
                gold_min=choices[0], gold_max=choices[-1], gain_min=gain_min, gain_max=gain_max,
                governance_gain_min=governance_min, governance_gain_max=governance_max, eligible=reason is None, reason=reason)


def quote(game, state, city_id, actor, kind, owner=None, *, absent=None):
    if not isinstance(kind, str) or kind not in ACTIONS or not isinstance(city_id, str) or city_id not in state.cities:
        raise GameError('都市開發參數無效。')
    from .officers import parse_officer_ref
    try:
        actor = parse_officer_ref(actor, game.catalog.rules)
    except (TypeError, ValueError) as error:
        raise GameError('請選擇有效的本城武將。') from error
    city = state.cities[city_id]
    return _quote(game, state, city, actor, kind, state.player if owner is None else owner,
                  _governor_bonus_percent(game, state, city, absent=absent), absent=absent)


def execute(game, state, payload, owner, *, batch_absent=None):
    """One accepted operation consumes one shared order and two seeded draws."""
    if not isinstance(payload, dict) or set(payload)-{'farm'} != {'city', 'actor', 'kind'}:
        raise GameError('都市開發參數無效。')
    offer = quote(game, state, payload['city'], payload['actor'], payload['kind'], owner, absent=batch_absent)
    if not offer['eligible']:
        raise GameError({'disabled': '本戰役未啟用都市開發。', 'at_capacity': '開發與統治度已達上限。',
                         'payroll': '須預留三個月官俸、欠薪與在建工程款。',
                         'gold': '本城資金不足，請備妥報價上限。', 'command_books': '本勢力命令書不足。'}
                        .get(offer['reason'], '請選擇本城健康、在場且可任職的執行武將。'))
    if 'farm' in payload and (offer['development'] != 'land' or payload['farm'] not in
                              agriculture.options(game, state, state.cities[payload['city']])):
        raise GameError('本城不符合屯田條件。')
    # Eligibility precedes every write/draw; Campaign commands execute on copies.
    # Only auto_turn supplies a roster snapshot after synchronizing ownership.
    if batch_absent is None:
        synchronize(game, state)
    city = state.cities[payload['city']]
    row = state.extension['city_development']['cities'][city.id]
    field, actor = offer['development'], offer['actor']
    index = state.rng.next() % 5
    work = _gold_choices(offer['intellect'])[index]
    price = offer.get('cost_basis')
    cost = disaster_costs.fee(disaster_costs.RESTORATION[index], price['factor']) if price else work
    gain = _effect(work, offer['skill'], 10+state.rng.next()%8, field,
                   0 if 'area_max' in offer else row[field], offer['governor_bonus_percent'])
    area_gain = 0
    if 'area_max' in offer:
        area_gain = farmland.reclamation(game,city.id,row,gain,state)
        gain = min(gain,farmland.limit(game,city.id)-row['land'])
    before, governance = row[field], row['governance']
    command_books.spend(state, city, payload['kind'])
    city.gold -= cost
    row[field] += gain
    queued = 'labor_per_km' in offer
    if area_gain and queued:
        farmland.queue(state, city.id, area_gain)
    elif area_gain:
        row['cropland'] += area_gain
    row['governance'] = min(100, governance + _governance_increase(field, gain))
    state.extension['officer_actions'][str(actor)] = state.turn
    if 'farm' in payload:
        agriculture.appoint(state, city, payload['farm'], actor)
    details = dict(actor=state.officers[actor].person_id, development=field, gold=cost,
                   before=before, after=row[field], gain=gain,
                   governance_before=governance, governance_after=row['governance'])
    if field != 'population':
        details['gain_scale'] = DEVELOPMENT_SCALE
    if area_gain:
        details['area_queued' if queued else 'area_gain'] = area_gain
    if price:
        details['cost_factor'] = price['factor']
    game._emit_event(state, 'city_developed', city_ids=[city.id], factions=[owner],
                     person_ids=[state.officers[actor].person_id], details=details)
    return details


def on_disaster(game, state, city_id, kind, severity):
    """Existing facility disaster residual percent also damages development.

    No new random draws; preparedness has already reduced this severity. This
    physical-development link is a remake adaptation, not the unrest algorithm.
    """
    if kind not in ('flood', 'drought') or not _int(severity, 0, 100):
        raise ValueError('City development disaster')
    if not _rules(game)['enabled'] or 'city_development' not in state.extension:
        return dict(land_loss=0, industry_loss=0)
    row = state.extension['city_development']['cities'][city_id]
    from .irrigation import residual
    land = residual(state, city_id, kind, state.turn, row['land']*severity//100)
    industry = row['industry']*severity//100 if kind == 'flood' else 0
    row['land'] -= land
    row['industry'] -= industry
    return dict(land_loss=land, industry_loss=industry)


def _unrest_band(governance):
    return 3 if governance < 20 else 2 if governance < 30 else 1 if governance < 40 else 0 if governance < 50 else -1


def month_rollover(game, state):
    if 'city_development' not in state.extension:
        return []
    pool, month = state.extension['city_development'], _month(state)
    if pool['last_month'] >= month:
        return []
    pool['last_month'] = month
    rules = _rules(game)
    if not rules['enabled'] or not rules['unrest_enabled']:
        return []
    results = []
    for key, city in sorted(state.cities.items()):
        row = pool['cities'][key]
        if city.owner == 'neutral':
            continue
        if row['cooldown']:
            row['cooldown'] -= 1
            continue
        governance = row['governance']
        index = _unrest_band(governance)
        if index < 0 or state.rng.next()%100 >= (5, 10, 30, 50)[index]:
            continue
        row['cooldown'] = 6
        category = ('population', 'resources', 'development')[state.rng.next()%3]
        losses = dict(gold_loss=0, grain_loss=0, population_loss=0, land_loss=0, industry_loss=0)
        if category == 'population':
            loss = (row['population']//100//16)*(1, 2, 3, 4)[index]*100
            row['population'] -= loss
            losses['population_loss'] = loss
        elif category == 'resources':
            for resource in ('gold', 'grain'):
                loss = getattr(city, resource)//16*(4, 6, 7, 8)[index]
                setattr(city, resource, getattr(city, resource)-loss)
                losses[resource+'_loss'] = loss
        else:
            for field in ('land', 'industry'):
                loss = row[field]//16*(4, 6, 7, 8)[index]
                row[field] -= loss
                losses[field+'_loss'] = loss
        details = dict(governance=governance, category=category, **losses)
        game._emit_event(state, 'civil_unrest', city_ids=[key], factions=[city.owner], person_ids=[], details=details)
        results.append(dict(city=key, **details))
    return results


def _organize(game, state, city, row, field):
    before = row[field]
    command_books.spend(state, city, 'organize_city')
    cap = LIMITS[field]
    if field=='land' and 'cropland' in row:
        cap = farmland.limit(game,city.id)
        if not farmland.clearance(game, state, city.id, row):
            row['cropland'] += farmland.reclamation(game,city.id,row,1,state)
    row[field] = min(cap, before + (POPULATION_UNIT if field == 'population' else 1))
    return dict(city=city.id, development=field, before=before, after=row[field],
                gain=row[field]-before, gold=0)


def stabilize(game, state, owner):
    """One urgent civic order after food relief and before optional purchases.

    Use the normal receipt as the guard, including after a save or interruption.
    The city must still belong to the acting owner. No change to another faction.
    """
    if (not seismic_belts.seasonal(state) or owner in (state.player, 'neutral')
            or state.phase != 'ai' or not command_books.can_spend(state, owner, 'organize_city')):
        return
    from .facilities import _ready
    rules = _rules(game)
    pool = state.extension.get('city_development')
    if (not pool or not _ready(state, owner) or not rules['enabled']
            or not rules['ai_enabled'] or not rules['unrest_enabled']):
        return
    ledger = state.extension['command_books']['factions'][owner]
    if any(r['kind'] == 'organize_city' for r in ledger['orders']):
        return
    # Avoid a world scan for each owner. The command ledger lists opening
    # holdings. Acquisitions join the regular development pass below.
    candidates = []
    for key in ledger['city_ids']:
        city = state.cities.get(key)
        row = pool['cities'].get(key)
        if city is None or city.owner != owner or not row or row['cooldown']:
            continue
        score = row['governance']
        band = _unrest_band(score)
        if band >= 0:
            candidates.append((-band, _unrest_band(score+1) == band, score, -row['population'], key))
    if candidates:
        key = min(candidates)[-1]
        result = _organize(game, state, state.cities[key], pool['cities'][key], 'governance')
        game._note(state, f'{game.catalog.map_cities[key]["name"]}整頓城政，統治度增加1。')
        return result


@agriculture.duty_scope
def auto_turn(game, state, owner, *, shortages=None, budgets=None, checked_unrest=False):
    """Use each remaining order on the best affordable city improvement."""
    from .facilities import _battle_ids, _ready, _resident
    from .grain_relief import imminent_shortages

    rules = _rules(game)
    if (owner == state.player or not rules['enabled'] or not rules['ai_enabled']
            or not _ready(state, owner) or not command_books.can_spend(state, owner)):
        return []
    synchronize(game, state)
    pool = state.extension['city_development']
    if pool['auto_turns'].get(owner) == state.turn:
        return []
    pool['auto_turns'][owner] = state.turn
    modern = seismic_belts.seasonal(state)
    first = None if checked_unrest else stabilize(game, state, owner)
    if first and not command_books.can_spend(state, owner):
        return [first]
    cities = {key: city for key, city in state.cities.items() if city.owner == owner}
    rows = {key: pool['cities'][key] for key in cities}
    totals = {field: sum(row[field] for row in rows.values()) for field in actions(state).values()}
    baselines = {field: max(1, sum(row['baseline'][field] for row in rows.values())) for field in totals}
    shortages = shortages or {}
    urgent = imminent_shortages(shortages)
    gold_floor = rules['ai_gold_floor']
    floors, population_caps = {}, {}
    if not modern and 'fiscal_balance' in state.extension:
        from . import fiscal
        floors = {key:fiscal.floors(state,city,gold_floor)[0] for key,city in cities.items()}
    if modern:
        from . import fiscal, payroll, seismic_recovery
        camps = seismic_recovery.sites(state)
        for key, city in cities.items():
            wages = (budgets[key]['wage_gold'] if budgets and key in budgets
                     else payroll.monthly_due(state, city)['gold'])
            floors[key] = (gold_floor + fiscal.MONTHS*wages + fiscal.commitments(state,city)[0]
                           if fiscal.enabled(state) else max(gold_floor, wages))
            town = town_level(game, state, key)
            blocked = camps.get(key, {}).get('waiting') or epidemics.active(state, key)
            if state.extension.get('farmland') and not blocked:
                from .city_economy import monthly_income
                population_caps[key] = farmland.support(monthly_income(game,key,state)['grain'],town)
            else:
                population_caps[key] = 0 if blocked else economy_rules.TOWN_AGRICULTURE[town].population_cap
    developers = {}
    minimum = {}
    absent = game._march_ids(state) | _battle_ids(state)
    for key, city in cities.items():
        if key in urgent or city.gold < floors.get(key,gold_floor) + _gold_choices(1)[-1]:
            continue
        actors = [(_profile(game,state,ident),ident) for ident in city.roster.officer_ids
                  if _resident(game, state, city, ident, working=True, healthy=True, absent=absent)]
        if actors:
            if modern and budgets and key in budgets and fiscal.enabled(state):
                # Follow-up transfers and personnel changes can post new officers
                # after the faction plan. Keep its margin, but never spend the
                # live payroll, even on cattle bought before the development order.
                floors[key] = max(floors[key], fiscal.floors(state, city)[0])
            # The most productive resident can differ for farms and trade.
            developers[key] = tuple((_gold_choices(p.intellect)[-1], ident, p) for p, ident in actors)
            minimum[key] = min(cost for cost, _, _ in developers[key])

    # Only a paid/unpaid change to population or land can change these
    # restoration prices within this loop. Gold and floors stay live.
    restoration = {}

    def price_list(key, field):
        if field != 'land' or not _restoring(state, rows[key]):
            return minimum[key], developers[key]
        if key not in restoration:
            scope = disaster_costs.district(game, state, key)
            candidates = tuple(
                (disaster_costs.fee(disaster_costs.RESTORATION[-1], disaster_costs.basis(scope, p)['factor']), ident, p)
                for _, ident, p in developers[key])
            restoration[key] = min(cost for cost, _, _ in candidates), candidates
        return restoration[key]

    def rank(key, field):
        city, row = cities[key], rows[key]
        priority = (0 if field == 'land' and key in shortages else
                    1 if field == 'industry' and city.gold <= 2 * gold_floor else 2)
        local = row[field] * 10000 // max(1, row['baseline'][field])
        faction = totals[field] * 10000 // baselines[field]
        governance = row['governance']
        if modern:
            danger = _unrest_band(governance) if rules['unrest_enabled'] and not row['cooldown'] else -1
            # A guaranteed +1 can unlock higher taxes on both grain and trade.
            step = tax_rate(min(100,governance+1)) > tax_rate(governance)
            return -danger, priority, not step, local + faction, governance, key, field
        return priority, local + faction, governance, key, field

    def fields(key):
        row = rows[key]
        return (field for field in totals if (row[field] < LIMITS[field] if field!='land' or 'cropland' not in row
                else row['land']<farmland.limit(game,key) or farmland.reclamation(game,key,row,1,state)>0)
                and (field != 'population' or key not in shortages and
                     (not modern or row[field] < population_caps[key])))

    results = [first] if first else []
    upkeep = {}
    kinds = {field: kind for kind, field in ACTIONS.items()}
    for _ in range(command_books.remaining(state, owner)):
        if not command_books.can_spend(state, owner):
            break
        paid = min((rank(key, field) for key in developers for field in fields(key)
                    if cities[key].gold >= floors.get(key, gold_floor) + price_list(key, field)[0]), default=None)
        if paid:
            *_, key, field = paid
            # Development changes gold, books and the row, never marching or
            # fighting units. Each paid order still obtains its own live quote.
            budget = cities[key].gold - floors.get(key, gold_floor)
            _, _, actor, fee = min((-development_skill(p, field), ref_sort_key(ident), ident, cost)
                                   for cost, ident, p in price_list(key, field)[1] if cost <= budget)
            order = dict(city=key, kind=kinds[field], actor=actor)
            if field == 'land' and agriculture.FIELD in state.extension:
                project = agriculture.recommend(game, state, cities[key], key in shortages, actor)
                if project in agriculture.CIVIL and agriculture.mode(state) == agriculture.OXEN:
                    from . import cattle_market
                    if cattle_market.procure(game, state, cities[key], budget - fee):
                        project = 'civil'
                if project:
                    order['farm'] = project
            receipt = execute(game, state, order, owner, batch_absent=absent)
            if field in ('population', 'land'):
                restoration.pop(key, None)
            totals[field] += receipt['gain']
            results.append(dict(city=key, **receipt))
            continue

        # Local officials can direct basic work with one order and no treasury
        # expense. This also gives a hungry city work while its gold buys food.
        candidates = [(row['governance'], key) for key, row in rows.items() if row['governance'] < LIMITS['governance']]
        if candidates:
            _, key = min(candidates)
            field = 'governance'
        else:
            unpaid = min((rank(key, field) for key in rows for field in fields(key)
                          if field != 'land' or (not _restoring(state, rows[key])
                          and ('cropland' not in rows[key] or rows[key]['land'] < farmland.limit(game,key)
                               or not farmland.clearance(game, state, key, rows[key])))), default=None)
            if unpaid is None:
                break
            *_, key, field = unpaid
        receipt = _organize(game, state, cities[key], rows[key], field)
        if field in ('population', 'land'):
            restoration.pop(key, None)
        gain = receipt['gain']
        if field in totals:
            totals[field] += gain
        upkeep[key, field] = upkeep.get((key, field), 0) + gain
        results.append(receipt)

    labels = {'governance': '統治度', 'land': '土地', 'industry': '產業', 'population': '人口'}
    for (key, field), gain in upkeep.items():
        game._note(state, f'{game.catalog.map_cities[key]["name"]}整頓城政，{labels[field]}增加{gain}。')
    return results


def actions(state):
    if 'city_revenue' in state.extension:
        return {k:v for k,v in ACTIONS.items() if v!='industry'}
    return ACTIONS


def view(game, state, *, cost_cache=None):
    if cost_cache is None:
        cost_cache = {}
    result = dict(schema=SCHEMA, enabled=_rules(game)['enabled'], limits=dict(LIMITS), cities={})
    if state is None:
        return result
    from .facilities import _resident
    active = actions(state)
    if 'city_revenue' in state.extension:
        result['limits'].pop('industry')
    for key, city in state.cities.items():
        row = _row(game, state, key)
        interactive = city.owner == state.player and state.phase == 'city'
        actors = sorted((ident for ident in city.roster.officer_ids
                         if interactive and _resident(game, state, city, ident, working=True, healthy=True)), key=ref_sort_key)
        governor_bonus_percent = _governor_bonus_percent(game, state, city) if actors else 0
        from . import fiscal
        keep = fiscal.floors(state,city)[0] if actors else 0
        quotes = {str(actor): {kind: _quote(game, state, city, actor, kind, state.player, governor_bonus_percent,
                                            cost_cache=cost_cache, keep=keep)
                              for kind in active} for actor in actors}
        best = {kind: min(actors, key=lambda ident: (-quotes[str(ident)][kind]['skill'], ref_sort_key(ident)))
                for kind in active} if actors else {}
        split = {} if agriculture.FIELD in state.extension else None
        revenue = {} if 'city_revenue' in state.extension else None
        if winter_climate.enabled(state):
            income, climate_income = climate_production(game, key, state, split=split, revenue=revenue)
            production = dict(income=income, climate_production=climate_income)
        else:
            production = dict(income=monthly_income(game, key, state, split=split, revenue=revenue))
        if revenue is not None:
            production['revenue'] = revenue
        if split:
            production['farm_output'] = split
        result['cities'][key] = dict(owner=city.owner, **{field: row[field] for field in result['limits']},
            **(dict(cropland=row['cropland'], land_cap=farmland.limit(game,key), grazing=farmland.GRAZING.get(key,0)) if 'cropland' in row else {}),
            garrison_spirit=max(0, row.get('garrison_spirit', 100)-epidemic_effects.spirit_penalty(state,key,city.owner)),
            baseline=copy_json(row['baseline']), cooldown=row['cooldown'], tax_rate=tax_rate(row['governance']),
            eligible_actors=actors, actor_quotes=quotes,
            actions={kind: copy_json(quotes[str(ident)][kind]) for kind, ident in best.items()},
            **production)
    return result


def validate(game, state):
    _rules(game)
    # A previous-format campaign is readable without rewriting a single byte.
    if 'city_development' not in state.extension:
        return
    pool = state.extension['city_development']
    if (not isinstance(pool, dict) or set(pool) != _POOL_FIELDS
            or pool['schema'] not in (LEGACY_SCHEMA, PREVIOUS_SCHEMA, SEEDED_SCHEMA, LUOYANG_SCHEMA,
                                      GIANT_CITY_SCHEMA, CAPITAL_SCHEMA, LARGE_CITY_SCHEMA,
                                      *_HUNDRED_PLACE_SCHEMAS)
            or not isinstance(pool['cities'], dict) or set(pool['cities']) != set(state.cities)):
        raise ValueError('City development schema')
    opening_month = game.catalog.data['start_year']*12+game.catalog.data['start_month']-1
    if not _int(pool['last_month'], opening_month, _month(state)):
        raise ValueError('City development monthly receipt')
    owners = set(game.catalog.factions)-{'neutral'}
    if (not isinstance(pool['auto_turns'], dict) or set(pool['auto_turns']) != owners
            or any(not _int(turn, 0, state.turn) for turn in pool['auto_turns'].values())):
        raise ValueError('City development AI receipt')
    schema = pool['schema']
    for key, city in state.cities.items():
        row = pool['cities'][key]
        required = _CITY_FIELDS
        if state.extension.get('farmland'):
            required = required | {'cropland'}
            if (not isinstance(row,dict) or not _int(row.get('cropland'),0,farmland.district(game,key,state,ceiling=True).capacity)
                    or not _int(row.get('land'),0,farmland.limit(game,key))):
                raise ValueError('Invalid district cultivation')
        if (not isinstance(row, dict) or set(row) - _CITY_OPTIONAL_FIELDS != required
                or not _int(row.get('garrison_spirit', 100), 0, 100) or row['owner'] != city.owner
                or not _int(row['cooldown'], 0, 6)):
            raise ValueError('City development city fields')
        _metrics({field: row[field] for field in LIMITS},state)
        baseline = opening_view(game.catalog, key, seed=state.seed, schema=schema)
        if 'population_from_founding' in row:
            population = _population_at_founding(game.catalog.data, key)
            if (schema == SCHEMA or row['population_from_founding'] is not True
                    or population is None or population == baseline['population']):
                raise ValueError('City development founding population')
            baseline['population'] = population
        if row['baseline'] != baseline:
            raise ValueError('City development immutable opening reference')

"""Optional agricultural production. The only payout is city_economy._normal_income."""
from . import canals
from .agro_data import BASE, EDITIONS
from .errors import GameError

FIELD = 'agriculture'
GIS, FARMS, HISTORY, AUTO = range(1, 5)
PROJECTS = ('civil', 'military', 'water', 'front')
# The last two waterways use the same completion month as the navigable map.
# These are localized gameplay estimates, not grants of territory or free stocks.
POLICIES = {
    'yingchuan': ((196, 10), 'wei', '許下屯田'),
    'hanzhong': ((232, 3), 'shu', '黃沙勸農'),
    'ruyin': (canals.WORKS['huaiyang'].opens, 'wei', '廣淮陽渠'),
    'danyang': (canals.WORKS['pogang'].opens, 'wu', '句容中道'),
}


def configure(game, state, mode):
    if type(mode) is not int or not GIS <= mode <= AUTO:
        raise GameError('農政設定無效。')
    state.extension[FIELD] = dict(mode=mode, projects={}, policies={})
    promote(game, state, opening=True)


def mode(state):
    return state.extension.get(FIELD, {}).get('mode', 0)


def promote(game, state, *, opening=False):
    """Initialize the opening once, then recognize the exact month before its income."""
    if mode(state) < HISTORY or game.catalog.data['main_scenario']['group'] == 'if':
        return
    policies = state.extension[FIELD]['policies']
    date = state.year, state.month
    for key, (when, owner, title) in POLICIES.items():
        if when > date or not opening and when != date or key in policies:
            continue
        city = state.cities.get(key)
        if city and city.owner == owner:
            policies[key] = owner
            if not opening:
                game._note(state, f'{title} · {game.catalog.map_cities[key]["name"]} · +2%')


def relinquish(state, key):
    pool = state.extension.get(FIELD)
    if pool:
        pool['projects'].pop(key, None)
        pool['policies'].pop(key, None)


def vacate_departures(game, state):
    # A new commissioner is appointed by the next reclamation order.
    # No new scan for an unstaffed region or an ordinary campaign.
    projects = state.extension.get(FIELD, {}).get('projects')
    if not projects:
        return
    from .facilities import _battle_ids
    absent = game._march_ids(state) | _battle_ids(state)
    for key, row in projects.items():
        actor = row['officer']
        if actor is not None and (actor in absent or not active_officer(state, state.cities[key], row)):
            row['officer'] = None


def validate(game, state):
    pool = state.extension[FIELD]
    if (not isinstance(pool, dict) or set(pool) != {'mode', 'projects', 'policies'}
            or type(pool['mode']) is not int or not GIS <= pool['mode'] <= AUTO
            or not isinstance(pool['projects'], dict) or not isinstance(pool['policies'], dict)):
        raise ValueError('Agriculture version')
    for key, owner in pool['policies'].items():
        if (key not in POLICIES or pool['mode'] < HISTORY or key not in state.cities
                or game.catalog.data['main_scenario']['group'] == 'if'
                or (state.year, state.month) < POLICIES[key][0]
                or owner != POLICIES[key][1] or state.cities[key].owner != owner):
            raise ValueError('Agriculture promotion')
    for key, row in pool['projects'].items():
        if (pool['mode'] < FARMS or key not in state.cities or not isinstance(row, dict)
                or set(row) != {'owner', 'kind', 'level', 'officer'}
                or row['owner'] != state.cities[key].owner or row['owner'] == 'neutral'
                or row['kind'] not in PROJECTS or type(row['level']) is not int
                or not 1 <= row['level'] <= 3 or row['officer'] is not None and
                (type(row['officer']) not in (int, str) or not active_officer(state, state.cities[key], row))):
            raise ValueError('Agricultural project')


def natural(catalog, key):
    data = catalog.data
    edition = data['start_year']*100 + data['start_month']
    return EDITIONS.get(edition, {}).get(key, BASE.get(key, 1000))


def frontier(game, state, city):
    from .diplomacy import allied
    for key in game.catalog.granary_neighbors.get(city.id, ()):
        other = state.cities.get(key)
        if (other and other.owner not in (city.owner, 'neutral')
                and not allied(state, city.owner, other.owner)):
            return True
    return False


def options(game, state, city):
    if mode(state) < FARMS or city.owner == 'neutral':
        return ()
    kinds = ['civil', 'water']
    if city.reserves >= 500:
        kinds.append('military')
        if frontier(game, state, city):
            kinds.append('front')
    return tuple(kinds)


def appoint(state, city, kind, officer):
    """One project per city. Switching the use of the fields restarts at level 1."""
    projects = state.extension[FIELD]['projects']
    prior = projects.get(city.id)
    same = prior and prior['owner'] == city.owner and prior['kind'] == kind
    level = min(3, prior['level'] + 1) if same else 1
    projects[city.id] = dict(owner=city.owner, kind=kind, level=level, officer=officer)


def active_officer(state, city, project):
    ident = project['officer']
    person = state.officers.get(ident)
    if (person is not None and person.alive and person.health > 0 and ident in city.roster.officer_ids
            and person.faction_id == city.owner
            and state.extension['civil_staff']['people'].get(ident, {}).get('working', True)):
        return person
    return None


def bonus(game, state, city, project, base):
    """Per mille of GIS production. Irrigation has diminishing returns in fertile zones."""
    if not project or project['owner'] != city.owner:
        return 0
    kind = project['kind']
    if kind in ('military', 'front') and city.reserves < 500:
        return 0
    if kind == 'front' and not frontier(game, state, city):
        return 0
    if kind == 'civil':
        population = state.extension['city_development']['cities'][city.id]['population']
        suitability = min(16, population//4000)
    elif kind == 'water':
        suitability = min(19, max(2, (1030-base)//6))
    else:
        suitability = 20 if kind == 'front' else 12
    person = active_officer(state, city, project)
    management = (person.profile.politics + person.profile.intellect)//20 if person else 0
    return 10 * project['level'] + suitability + management


def factor(game, state, key):
    base = natural(game.catalog, key)
    pool = state.extension[FIELD]
    if pool['mode'] < FARMS or key not in state.cities:
        return base
    city = state.cities[key]
    extra = bonus(game, state, city, pool['projects'].get(key), base)
    if pool['policies'].get(key) == city.owner:
        extra += 20
    return base + base * min(extra, 80)//1000


def details(game, state, key):
    pool = state.extension[FIELD]
    city = state.cities[key]
    output = dict(natural=natural(game.catalog, key), total=factor(game, state, key))
    if pool['mode'] < FARMS:
        return output
    output['choices'] = list(options(game, state, city)) if city.owner == state.player else []
    if pool['policies'].get(key) == city.owner:
        output['policy'] = POLICIES[key][2]
    row = pool['projects'].get(key)
    if row and city.owner == row['owner']:
        officer = active_officer(state, city, row)
        title = '勸農官'
        if city.owner == 'wei' and (196, 10) <= (state.year, state.month) < (264, 1):
            title = '典農中郎將' if row['level'] == 3 else '典農校尉'
        output.update(kind=row['kind'], level=row['level'], office=title,
                      officer=game.person_name(state, row['officer']) if officer else None,
                      active=bool(bonus(game, state, city, row, output['natural'])))
    return output


def recommend(game, state, city, shortage):
    """Called only after a paid land order has cleared the relief and payroll checks."""
    if mode(state) != AUTO:
        return None
    available = options(game, state, city)
    if 'front' in available and shortage:
        return 'front'
    if natural(game.catalog, city.id) < 960:
        return 'water'
    if 'military' in available and state.extension['city_development']['cities'][city.id]['population'] < 40000:
        return 'military'
    return 'civil'

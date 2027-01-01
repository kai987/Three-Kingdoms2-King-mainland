"""Optional agricultural production. The only payout is city_economy._normal_income."""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from typing import NamedTuple

from . import canals, farmland
from .agro_data import BASE, EDITIONS
from .errors import GameError

FIELD = 'agriculture'
GIS, FARMS, HISTORY, AUTO, OXEN = range(1, 6)
# Capacity in teams, never a historical census of animals. Regional analogues
# are distinct from sites where husbandry or acquisition is explicitly attested.
OX_DISTRICTS = {
    'jincheng': 'jincheng', 'hedong': 'hedong', 'jianning': 'nanzhong', 'zhouhu': 'zhouhu',
    **dict.fromkeys('longxi wuwei zhangye jiuquan shuofang wuyuan yunzhong yanmen dai shanggu liaoxi'.split(), 'north'),
    **dict.fromkeys('yunnan yongchang yuexi zangke shujun'.split(), 'southwest'),
    **dict.fromkeys('jiaozhi jiuzhen hepu cangwu nanhai lingling guiyang changsha danyang lujiang wujun'.split(), 'south'),
    'buyeo': 'buyeo', 'danhan': 'xianbei', 'east_xianbei': 'xianbei', 'wudu': 'di',
    **dict.fromkeys('zhangbei khovd orkhon tuul kerulen selenga yueban wusun liucheng'.split(), 'steppe'),
    **dict.fromkeys('kangju dayuan khwarazm sogd balkh emshi termez dalverzin'.split(), 'central'),
    **dict.fromkeys('taxila purusa mathura saketa kausambi pataliputra campa tamralipti ujjain paithan vijayapuri'.split(), 'zebu'),
}
# Notes about presence, use and scarcity do not turn a locality into an exporter.
OX_NOTES = {
    'yilou': 'yilou', 'dongye': 'dongye', 'okjeo': 'okjeo', 'shule': 'shule',
    'saro': 'han', 'gaya': 'han', 'mokji': 'mahan', 'baekje': 'mahan',
    **dict.fromkeys('tsushima iki matsura ito na fumi yamatai kuna toma'.split(), 'wa'),
    **dict.fromkeys('shanshan yutian wucha dunhuang'.split(), 'kunlun'),
    **dict.fromkeys('cheshi qiuci yanqi xiyu'.split(), 'oasis'),
    **dict.fromkeys('huangzhong liangshao zhangzhung'.split(), 'highland'),
    'shan': 'southwest_border',
}
LOCAL_TEAMS, REGIONAL_TEAMS = 8, 10
ARMY = ('military', 'front')
CIVIL = {'civil': 6, 'civil_private': 5}
PROJECTS = (*CIVIL, 'water', *ARMY)
REFORM = (264, 1)  # The chronicle identifies the year, not the month.
MIN_GARRISON = 500
FULL_CREW = 1200
_DUTY = ContextVar('farming_duty', default=None)
# The last two waterways use the same completion month as the navigable map.
# These are localized gameplay estimates, not grants of territory or free stocks.
POLICIES = {
    'yingchuan': ((196, 10), 'wei', '許下屯田'),
    'hanzhong': ((232, 3), 'shu', '黃沙勸農'),
    'ruyin': (canals.WORKS['huaiyang'].opens, 'wei', '廣淮陽渠'),
    'danyang': (canals.WORKS['pogang'].opens, 'wu', '句容中道'),
}


def configure(game, state, mode):
    if type(mode) is not int or not GIS <= mode <= OXEN:
        raise GameError('農政設定無效。')
    state.extension[FIELD] = dict(mode=mode, projects={}, policies={})
    promote(game, state, opening=True)


def mode(state):
    return state.extension.get(FIELD, {}).get('mode', 0)


def reformed(game, state, owner, date=None):
    return (owner == 'wei' and mode(state) >= HISTORY
            and (date or (state.year, state.month)) >= REFORM
            and game.catalog.data['main_scenario']['group'] != 'if')


def civil_teams(state, city, level):
    # Existing residents, not new population or a second draft of soldiers.
    population = state.extension['city_development']['cities'][city.id]['population']
    return min(10 * level, population // 2500)


def uses_oxen(key):
    return OX_NOTES.get(key) not in ('wa', 'mahan')


def private_teams(state, city, level):
    count = civil_teams(state, city, level)
    if mode(state) != OXEN:
        return count
    if not uses_oxen(city.id):
        return 0
    return min(count, 4) if city.id == 'okjeo' else count


def promote(game, state, *, opening=False):
    """Initialize the opening once, then recognize the exact month before its income."""
    market = state.extension.get(FIELD, {}).get('market')
    if market and market['year'] < state.year:
        market.update(year=state.year, sold={})
    if mode(state) < HISTORY or game.catalog.data['main_scenario']['group'] == 'if':
        return
    policies = state.extension[FIELD]['policies']
    date = state.year, state.month
    if date == REFORM and not opening:
        projects = state.extension[FIELD]['projects']
        civilian = [key for key, row in projects.items()
                    if row['owner'] == 'wei' and row['kind'] in CIVIL]
        affected = policies.pop('yingchuan', None)
        for key in civilian:
            del projects[key]
        if civilian or affected:
            game._note(state, '罷屯田官，民屯歸郡縣。軍屯照舊。')
    for key, (when, owner, title) in POLICIES.items():
        if key == 'yingchuan' and date >= REFORM:
            continue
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
    if (not isinstance(pool, dict) or set(pool) - {'market','freight'} != {'mode', 'projects', 'policies'}
            or type(pool['mode']) is not int or not GIS <= pool['mode'] <= OXEN
            or not isinstance(pool['projects'], dict) or not isinstance(pool['policies'], dict)):
        raise ValueError('Agriculture version')
    if 'market' in pool:
        from . import cattle_market
        cattle_market.validate(state, pool['market'])
    if 'freight' in pool:
        from . import cattle_freight
        cattle_freight.validate(game,state,pool['freight'])
    for key, owner in pool['policies'].items():
        if (key not in POLICIES or pool['mode'] < HISTORY or key not in state.cities
                or game.catalog.data['main_scenario']['group'] == 'if'
                or key == 'yingchuan' and (state.year, state.month) >= REFORM
                or (state.year, state.month) < POLICIES[key][0]
                or owner != POLICIES[key][1] or state.cities[key].owner != owner):
            raise ValueError('Agriculture promotion')
    for key, row in pool['projects'].items():
        if (pool['mode'] < FARMS or key not in state.cities or not isinstance(row, dict)
                or state.extension.get('farmland') and farmland.GRAZING.get(key)==100
                or set(row) - {'months'} != {'owner', 'kind', 'level', 'officer'}
                or type(row.get('months', 0)) is not int or not 0 <= row.get('months', 0) <= 2
                or row.get('months') and row['kind'] not in ARMY
                or row['owner'] != state.cities[key].owner or row['owner'] == 'neutral'
                or row['kind'] not in PROJECTS or type(row['level']) is not int
                or row['kind'] in CIVIL and reformed(game, state, row['owner'])
                or not 1 <= row['level'] <= 3 or row['officer'] is not None and
                (type(row['officer']) not in (int, str) or not active_officer(state, state.cities[key], row))):
            raise ValueError('Agricultural project')


def natural(catalog, key):
    data = catalog.data
    edition = data['start_year']*100 + data['start_month']
    if key in ('piling', 'xiangcheng'):
        key = data['city_foundings'][key]['parent']
    return EDITIONS.get(edition, {}).get(key, BASE.get(key, 1000))


def land_neighbors(game, state, city):
    from .route_network import available
    for key, route, leg in game.catalog.farm_border_routes.get(city.id, ()):
        if not available(route, state.year, state.month):
            continue
        if leg is not route and any(stop in state.cities for stop in leg['via']):
            continue
        other = state.cities.get(key)
        if other:
            yield other


def frontier(game, state, city):
    from .diplomacy import allied
    return any(other.owner not in (city.owner, 'neutral') and not allied(state, city.owner, other.owner)
               for other in land_neighbors(game, state, city))


def _district_shares(game, state, source):
    # Separate reserve from local capacity. Multiple roads to one destination
    # never multiply its share. Leave the indivisible remainder unassigned.
    neighbors = {c.id for c in land_neighbors(game, state, source)
                 if c.owner == source.owner and c.id != source.id and uses_oxen(c.id)}
    share = REGIONAL_TEAMS // len(neighbors) if neighbors else 0
    return dict.fromkeys(neighbors, share)


def batch_cache(game, state):
    scope = _DUTY.get()
    return scope[2] if scope and scope[0] is game and scope[1] is state else {}


def oxen(game, state, city):
    # Memoized in a read batch only. Ownership, calendar and city activation
    # can all change before the next order. There is no durable herd snapshot.
    memo = batch_cache(game, state)
    key = ('capacity', city.id)
    if key not in memo:
        district = OX_DISTRICTS.get(city.id)
        local = LOCAL_TEAMS + (REGIONAL_TEAMS if district else 0)
        if not uses_oxen(city.id):
            local = 0
        elif city.id == 'okjeo':
            local = 4
        incoming = {}
        if local and city.owner != 'neutral':
            for other in land_neighbors(game, state, city):
                if other.owner != city.owner or other.id not in OX_DISTRICTS:
                    continue
                origin = ('outbound', other.id)
                if origin not in memo:
                    memo[origin] = _district_shares(game, state, other)
                if share := memo[origin].get(city.id):
                    incoming[other.id] = share
        memo[key] = dict(district=district or OX_NOTES.get(city.id), local=local,
                         incoming=incoming, total=local+sum(incoming.values()))
    # Purchases can occur within an AI batch, so only cache the physical network.
    extra = state.extension[FIELD].get('market', {}).get('bought', {}).get(city.id, 0)
    return dict(memo[key], purchased=extra, total=memo[key]['total']+extra)


def staffed(game, state, city, project):
    if mode(state) == OXEN and project['kind'] == 'civil':
        return min(civil_teams(state, city, project['level']), oxen(game, state, city)['total'])
    return private_teams(state, city, project['level'])


@contextmanager
def reading_duty(game, state):
    """Read-only snapshot of absences and threats. Discard before a troop move."""
    prior = _DUTY.get()
    if (FIELD not in getattr(state, 'extension', {}) or mode(state) < FARMS
            or prior is not None and prior[0] is game and prior[1] is state):
        yield
        return
    token = _DUTY.set((game, state, {}))
    try:
        yield
    finally:
        _DUTY.reset(token)


def duty_scope(func):
    @wraps(func)
    def scoped(game, state, *args, **kwargs):
        if FIELD not in getattr(state, 'extension', {}):
            return func(game, state, *args, **kwargs)
        with reading_duty(game, state):
            return func(game, state, *args, **kwargs)
    return scoped


def absent_for_duty(game, state):
    from . import city_economy
    memo = batch_cache(game, state)
    if 'absent' not in memo:
        memo['absent'] = city_economy.absent_troops(game, state)
    return memo['absent']


def rotation(game, state, city, stationed=None):
    """Use the ration ledger's active troops. Neither reliefs nor reserves are extra troops."""
    from . import city_economy
    memo = batch_cache(game, state)
    if stationed is None:
        active = memo.get('duty_garrisons', {})
        if city.id in active:
            stationed = active[city.id]
        else:
            stationed = city_economy.stationed_troops(
                game, state, absent_for_duty(game, state), cities={city.id:city}).get(city.id, 0)
    if 'targets' not in memo:
        targets = {r['target'] for r in state.extension.get('travel', {}).get('marches', ())
                   if r['kind'] == 'attack' and r['target'] in state.cities
                   and state.cities[r['target']].owner != r['owner']}
        if state.battle:
            targets.add(state.battle['target'])
        memo['targets'] = targets
    alarm = city.id in memo['targets']
    # Deng Ai's 40,000 out of 50,000 is the peacetime reference. Reversing
    # the ratio in an emergency is a game rule. Never debit the combat roster.
    workers = stationed * (1 if alarm else 4) // 5 if stationed >= MIN_GARRISON else 0
    return dict(garrison=stationed, alarm=alarm, workers=workers, relief=stationed-workers)


def options(game, state, city, duty=None):
    if mode(state) < FARMS or city.owner == 'neutral':
        return ()
    if state.extension.get('farmland') and farmland.GRAZING.get(city.id) == 100:
        return ()
    kinds = list(CIVIL) if not reformed(game, state, city.owner) and private_teams(state, city, 1) else []
    kinds.append('water')
    if (duty or rotation(game, state, city))['garrison'] >= MIN_GARRISON:
        kinds.append('military')
        if frontier(game, state, city):
            kinds.append('front')
    return tuple(kinds)


def appoint(state, city, kind, officer):
    """One project per city. Switching the use of the fields restarts at level 1."""
    projects = state.extension[FIELD]['projects']
    prior = projects.get(city.id)
    same = (prior and prior['owner'] == city.owner
            and (prior['kind'] == kind or prior['kind'] in CIVIL and kind in CIVIL))
    level = min(3, prior['level'] + 1) if same else 1
    record = dict(owner=city.owner, kind=kind, level=level, officer=officer)
    if kind in ARMY and prior and prior['kind'] in ARMY and prior['owner'] == city.owner:
        record['months'] = prior.get('months', 0)
    projects[city.id] = record


def active_officer(state, city, project):
    ident = project['officer']
    person = state.officers.get(ident)
    if (person is not None and person.alive and person.health > 0 and ident in city.roster.officer_ids
            and person.faction_id == city.owner
            and state.extension['civil_staff']['people'].get(ident, {}).get('working', True)):
        return person
    return None


def bonus(game, state, city, project, base, duty=None):
    """Per mille of GIS production. Irrigation has diminishing returns in fertile zones."""
    if not project or project['owner'] != city.owner:
        return 0
    kind = project['kind']
    if kind == 'front' and not frontier(game, state, city):
        return 0
    if kind in CIVIL:
        population = state.extension['city_development']['cities'][city.id]['population']
        suitability = min(16, population//4000)
    elif kind == 'water':
        suitability = min(19, max(2, (1030-base)//6))
    else:
        suitability = 20 if kind == 'front' else 12
    person = active_officer(state, city, project)
    management = 0
    if person:
        from .battle_command import rating
        manage = rating(person) if kind in ARMY else person.profile.intellect
        management = (person.profile.politics + manage)//20
    amount = 10 * project['level'] + suitability + management
    if kind in CIVIL:
        teams = staffed(game, state, city, project)
        # A larger site adds capacity. Never dilute the yield of staffed plots.
        return teams + (suitability + management) * min(teams, 10) // 10
    if kind in ARMY:
        duty = duty or rotation(game, state, city)
        limit = FULL_CREW // 4 if duty['alarm'] else FULL_CREW
        return amount * min(duty['workers'], limit) // FULL_CREW
    return amount


def settle_service(game, state):
    # Close one duty month at the regular income boundary before training.
    for key, project in state.extension.get(FIELD, {}).get('projects', {}).items():
        if project['kind'] not in ARMY:
            continue
        city = state.cities[key]
        if not bonus(game, state, city, project, natural(game.catalog, key)):
            project['months'] = 0
            continue
        months = project.get('months', 0) + 1
        project['months'] = months % 3
        if months == 3:
            row = state.extension['city_development']['cities'][key]
            if row.get('garrison_spirit', 100) > 90:
                row['garrison_spirit'] = row.get('garrison_spirit', 100) - 1


class Rates(NamedTuple):
    normal: int  # Geography and policy, not subject to the oxen contract.
    gross: int   # All harvested grain including the project.
    tenths: int  # Treasury fraction of the increment only.

    @property
    def net(self):
        return self.normal + (self.gross - self.normal) * self.tenths // 10


def rates(game, state, key, date=None, duty=None):
    base = farmland.natural(game, state, key)
    pool = state.extension[FIELD]
    if pool['mode'] < FARMS or key not in state.cities:
        return Rates(base, base, 10)
    city = state.cities[key]
    project = pool['projects'].get(key)
    closed = reformed(game, state, city.owner, date)
    policy = 20 if pool['policies'].get(key) == city.owner and not (closed and key == 'yingchuan') else 0
    crop = 100-farmland.GRAZING.get(key,0) if state.extension.get('farmland') else 100
    normal = base + base * policy * crop // 100000
    if not project or project['owner'] != city.owner or closed and project['kind'] in CIVIL:
        return Rates(normal, normal, 10)
    extra = bonus(game, state, city, project, base, duty)
    return Rates(normal, base + base * min(extra+policy, 80)*crop//100000, CIVIL.get(project['kind'], 10))


def factor(game, state, key):
    return rates(game, state, key).net


def divide(normal, gross, tenths):
    """Divide whole units. The farmer keeps any indivisible remainder."""
    public = (gross-normal)*tenths//10
    return dict(ordinary=normal, harvest=gross-normal, public=public, retained=gross-normal-public)


# Local reading notes, not claims of a permanent garrison, ownership or a
# second income bonus. The dates are display thresholds for historical games.
EXAMPLES = {
    'huai': ((241, 4), 'wei', ('ruyin', 'hefei', 'qiao', 'jiujiang')),
    'wei_river': ((234, 4), 'shu', ('hanzhong',)),
    'tazhong': ((262, 12), 'shu', ('wudu',)),
    'piling': ((239, 1), 'wu', ('wujun', 'xindu')),
}


def example(game, state, city):
    if mode(state) < HISTORY or game.catalog.data['main_scenario']['group'] == 'if':
        return None
    if game.catalog.data.get('diannong_seats'):
        date = state.year, state.month
        if city.id == 'yingchuan' and city.owner == 'wei' and POLICIES['yingchuan'][0] <= date < REFORM:
            return 'xiangcheng_office'
        if city.id == 'piling' and city.owner == 'wu' and date < (281, 1):
            return 'piling_office'
    # The opening determines the station. A Liuzhong start does not move on its own.
    if city.id == 'xiyu' and game.catalog.data.get('xiyu_station') == 'haitou' and city.owner == 'wei':
        return 'loulan'
    for label, (when, owner, local) in EXAMPLES.items():
        if city.id in local and city.owner == owner and (state.year, state.month) >= when:
            return label
    return None


def details(game, state, key, stationed=None):
    pool = state.extension[FIELD]
    city = state.cities[key]
    base = farmland.natural(game, state, key)
    if pool['mode'] < FARMS:
        return dict(natural=base, total=base)
    row = pool['projects'].get(key)
    military = row and row['kind'] in ARMY
    own = city.owner == state.player
    duty = rotation(game, state, city, stationed) if own or military else None
    terms = rates(game, state, key, duty=duty)
    output = dict(natural=base, total=terms.net,
                  choices=list(options(game, state, city, duty)) if own else [])
    if reformed(game, state, city.owner):
        output['reformed'] = True
    if pool['mode'] == OXEN and key in OX_DISTRICTS:
        from . import cattle_market
        output['cattle_stock'] = cattle_market.remaining(state, key) if city.owner!='neutral' else 0
    if pool['mode'] == OXEN and 'reformed' not in output and city.owner != 'neutral':
        supply = oxen(game, state, city)
        level = min(3, row['level']+1) if row and row['kind'] in CIVIL else 1
        target = civil_teams(state, city, level)
        output['oxen'] = dict(district=supply['district'], local=supply['local'], total=supply['total'],
                              purchased=supply['purchased'],
                              sources=[[game.catalog.map_cities[k]['name'], n]
                                       for k,n in sorted(supply['incoming'].items())],
                              public=min(target, supply['total']), private=private_teams(state, city, level))
        if own and 'freight' in pool:
            from . import cattle_freight
            output['oxen']['pending'] = cattle_freight.pending(state,key)
        if own and target > supply['total']:
            from . import cattle_market
            output['oxen']['shortage'] = cattle_market.demand(game,state,city)
            if 'freight' in pool and output['oxen']['shortage']:
                from . import cattle_routes
                output['oxen']['excluded'] = cattle_routes.excluded(game,state,city)
            output['oxen']['offers'] = [dict(b, name=game.catalog.map_cities[b['source']]['name'])
                                        for b in cattle_market.offers(game,state,city)]
    if story := example(game, state, city):
        output['example'] = story
    if duty and own:
        output['duty'] = dict(duty, months=row.get('months', 0) if military else 0)
    if pool['policies'].get(key) == city.owner:
        output['policy'] = POLICIES[key][2]
    if row and city.owner == row['owner']:
        officer = active_officer(state, city, row)
        title = '軍屯主將' if military else '勸農官'
        if row['kind'] in CIVIL:
            output.update(teams=staffed(game, state, city, row), tenths=terms.tenths)
            if city.owner == 'wei' and (196, 10) <= (state.year, state.month) < REFORM:
                title = ('典農都尉', '典農校尉', '典農中郎將')[row['level'] - 1]
        output.update(kind=row['kind'], level=row['level'], office=title,
                      officer=game.person_name(state, row['officer']) if officer else None,
                      active=terms.gross > terms.normal)
    return output


def recommend(game, state, city, shortage, actor=None):
    """Called only after a paid land order has cleared the relief and payroll checks."""
    if mode(state) < AUTO:
        return None
    duty = rotation(game, state, city)
    available = options(game, state, city, duty)
    if not available:
        return None
    row = state.extension['city_development']['cities'][city.id]
    rested = not duty['alarm'] and duty['workers'] >= FULL_CREW and row.get('garrison_spirit', 100) >= 95
    if rested and 'front' in available and shortage:
        return 'front'
    if natural(game.catalog, city.id) < 960:
        return 'water'
    if rested and 'military' in available and row['population'] < 40000:
        return 'military'
    if 'civil' not in available:
        return None
    if mode(state) == OXEN:
        prior = state.extension[FIELD]['projects'].get(city.id)
        level = min(3, prior['level']+1) if prior and prior['kind'] in CIVIL else 1
        base = natural(game.catalog, city.id)
        def take(kind):
            trial = dict(kind=kind, level=level, officer=actor, owner=city.owner)
            return bonus(game, state, city, trial, base) * CIVIL[kind]
        if take('civil_private') > take('civil'):
            return 'civil_private'
    return 'civil'

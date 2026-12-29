"""Cumulative, opt-in council rules. No side effects when reading saves or quotes."""
from .errors import GameError

FIELD = 'operational_rules'


def stage(state):
    return state.extension.get(FIELD, {}).get('stage', 0)


def compatible(state, n):
    return (type(n) is int and 22 <= n <= 24 and state.extension.get('grain_delivery') == 2
            and state.extension.get('strategy_council', {}).get('industry', {}).get('stage') == 8)


def configure(state, n):
    if not compatible(state, n):
        raise GameError('軍政試行需要㉑糧運及八階工坊。')
    state.extension[FIELD] = dict(stage=n, navy_turn=0, quay={})
    if n >= 24:
        state.extension[FIELD].update(realm={}, district={}, city={}, seats={}, last={}, sales={})


def validate(game, state):
    rules = state.extension[FIELD]
    if not isinstance(rules, dict) or not compatible(state, rules.get('stage')):
        raise ValueError('Invalid council rules')
    keys = {'stage', 'navy_turn', 'quay'}
    if 'support' in rules:
        if rules['support'] is not True:
            raise ValueError('Invalid realm support policy')
        keys.add('support')
        if 'winter_supply' in rules:
            if rules['winter_supply'] is not True:
                raise ValueError('Invalid winter supply policy')
            keys.add('winter_supply')
    if stage(state) >= 24:
        keys.update(('realm', 'district', 'city', 'seats', 'last', 'sales'))
    if (set(rules) != keys or type(rules['navy_turn']) is not int
            or not 0 <= rules['navy_turn'] <= state.turn or not isinstance(rules['quay'], dict)):
        raise ValueError('Invalid naval accounting')
    for k, n in rules['quay'].items():
        if k not in state.cities or type(n) is not int or not 0 < n <= 10**9:
            raise ValueError('Invalid quay stores')
    if stage(state) >= 24:
        validate_rights(game, state, rules)


def command_id(state, key):
    """Only commissioned children qualify alongside historical officers."""
    if type(key) is int:
        return True
    if stage(state) < 23 or type(key) is not str or key not in state.officers:
        return False
    from . import civil_staff, households
    child = state.extension.get(households.FIELD, {}).get('children', {}).get(key)
    person = state.extension.get('civil_staff', {}).get('people', {}).get(key)
    return bool(child and person and person.get('birth_month') == child['birth']
                and civil_staff.month_index(state) - child['birth'] >= households.AGE * 12)


def fit(state, city, key):
    from . import domestic
    return (command_id(state, key) and key in city.roster.officer_ids
            and domestic._working(state, city.owner, key))


# The first four rights enable autonomous economic work. The others narrow
# existing mandates (appointments, development policy, district orders).
ECONOMY = ('production', 'food', 'grain', 'payroll')
DEFAULT = dict.fromkeys(ECONOMY, False) | dict.fromkeys(
    ('market', 'development', 'personnel', 'recruit', 'training'), True)


def _seats(council):
    return {k: seat for seat, row in council.get('districts', {}).items() for k in row['members']}


def sync(state, council):
    """Rebuild once on district edits and campaign reconciliation, never per candidate."""
    if stage(state) < 24:
        return
    rules = state.extension[FIELD]
    rules['seats'] = _seats(council)
    for seat in list(rules['district']):
        if seat not in council.get('districts', {}):
            del rules['district'][seat]
    for group in ('city', 'sales'):
        for k, row in list(rules[group].items()):
            if row['owner'] != state.cities[k].owner:
                del rules[group][k]


def layers(state, city):
    rules = state.extension[FIELD]
    seat = rules['seats'].get(city.id)
    local = rules['city'].get(city.id, {})
    return (rules['realm'].get(city.owner, {}), rules['district'].get(seat, {}),
            local.get('rights', {}) if local.get('owner') == city.owner else {})


def allowed(state, city, task):
    if city.owner != state.player:
        return True
    if stage(state) < 24:
        if task in ECONOMY:
            return state.extension['strategy_council']['industry']['towns'][city.id]['auto']
        return True
    realm, district, local = layers(state, city)
    return local.get(task, district.get(task, realm.get(task, DEFAULT[task])))


def valid_rights(row):
    return isinstance(row, dict) and row.keys() <= DEFAULT.keys() and all(type(v) is bool for v in row.values())


def set_rights(state, city, scope, rights):
    if (stage(state) < 24 or scope not in ('realm', 'district', 'city')
            or city.owner != state.player or not valid_rights(rights)):
        raise GameError('委任範圍或權限無效。')
    rules = state.extension[FIELD]
    key = city.id
    if scope == 'realm':
        key = city.owner
    elif scope == 'district':
        key = rules['seats'].get(key)
        if not key:
            raise GameError('此城未編入軍團。')
    if rights:
        rules[scope][key] = (dict(owner=city.owner, rights=dict(rights))
                             if scope == 'city' else dict(rights))
    else:
        rules[scope].pop(key, None)


def record_sale(state, city, kind, good):
    if stage(state) < 24 or city.owner != state.player:
        return
    sales = state.extension[FIELD]['sales']
    month = 12*state.year + state.month
    if sales.get(city.id, {}).get('month') != month:
        sales[city.id] = dict(owner=city.owner, month=month, market={}, payroll={})
    counts = sales[city.id][kind]
    counts[good] = counts.get(good, 0) + 1


def validate_rights(game, state, rules):
    from . import city_revenue
    def check(condition):
        if not condition:
            raise ValueError('Invalid delegation')
    check(all(isinstance(rules[k], dict) for k in ('realm','district','city','last','sales','seats')))
    council = state.extension['strategy_council']
    check(rules['seats'] == _seats(council))
    for k, row in rules['realm'].items():
        check(k in game.catalog.factions and k != 'neutral' and valid_rights(row))
    for k, row in rules['district'].items():
        check(k in council.get('districts', {}) and valid_rights(row))
    for k, row in rules['city'].items():
        check(k in state.cities and isinstance(row,dict) and set(row)=={'owner','rights'}
              and row['owner']==state.cities[k].owner and valid_rights(row['rights']))
    for k, turn in rules['last'].items():
        check(k in state.cities and type(turn) is int and 0 < turn <= state.turn)
    for k, row in rules['sales'].items():
        check(k in state.cities and isinstance(row,dict) and set(row)=={'owner','month','market','payroll'}
              and row['owner']==state.cities[k].owner and type(row['month']) is int
              and 0 < row['month'] <= city_revenue.period(state))
        for task in ('market','payroll'):
            check(isinstance(row[task],dict) and all(g in city_revenue.PRICES and type(n) is int and 0 < n <= 6
                  for g,n in row[task].items()))


def preview(state, city, officers, workers, ledger):
    from . import city_revenue, command_books, domestic, fiscal, industry, specialists
    rules = state.extension[FIELD]
    council = state.extension['strategy_council']
    realm, district, local = layers(state, city)
    seat = rules['seats'].get(city.id)
    row = council.get('districts', {}).get(seat, {})
    post = domestic.appointments(state, city.owner)
    policy = post.get('policy', {})
    wages, rations = fiscal.floors(state, city)
    gold = wages + policy.get('gold_floor',0)
    grain = rations + policy.get('grain_floor',0)
    town = industry.pool(state)['towns'][city.id]
    sales = rules['sales'].get(city.id, {})
    reserves = {g:industry.policy(town,g)['reserve'] for g in town['stock'] if g in city_revenue.PRICES}
    market = city_revenue.choices(state,city)
    return dict(defaults=DEFAULT, realm=realm, district=district, city=local, seat=seat,
                rights=DEFAULT | realm | district | local, leader=row.get('leader'), policy=row.get('policy'),
                roles={job:specialists.assigned(post,job,workers) for job in specialists.WEIGHTS},
                master=town['master'] if town['master'] in officers else None,
                books=command_books.remaining(state, city.owner), gold=gold,
                productionGold=max(650,wages+max(500,policy.get('gold_floor',0))+200),
                productionGrain=2500+rations,
                grain=max(grain,city.grain-ledger['free'],row.get('grain',0)),
                goods={g:[town['stock'][g], r, market.get(g,0)] for g,r in reserves.items()},
                sold=sales if sales.get('month')==city_revenue.period(state) else {},
                prices={g:city_revenue.PRICES[g] for g in sales.get('market',{}).keys() | sales.get('payroll',{}).keys()})

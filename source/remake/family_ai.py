"""Annual marriage review for AI realms in the optional family simulation."""
from collections import Counter, defaultdict

from . import city_economy, civil_staff, command_books, fiscal, households as h, payroll


def _future(age):
    # Planning allowance only. Never suppress an actual conception or delivery.
    # One prospective seat per full year under 35, then a smaller allowance.
    return max(0, 35 - age) + max(0, (h.LAST_BIRTH - max(35, age) + 1) // 2)


def _reserves(game, state, owners):
    pool = state.extension[h.FIELD]
    homes = h._homes(state)
    pending, families = Counter(), Counter()
    for group in (pool['children'], pool.get('matches', {})):
        for key, row in group.items():
            if key not in state.officers and not row.get('retired'):
                city = h._residence(state, pool['couples'][row['pair']], homes, child=group is pool['children'])
                if city:
                    pending[city.owner] += 1
    for pair in pool['couples']:
        city = h._residence(state, pair, homes)
        if city and city.owner in owners:
            active = h._active(state, pair)
            age = h._age(game, state, pair['parents'][1])
            if active and age < h.LAST_BIRTH:
                families[city.owner] += 1
                pending[city.owner] += _future(age)
            pending[city.owner] += int('due' in pair)
    return pending, families


def _budget(game, state, cities):
    # Reserve municipal outlays as well as recurring wages and room for transfers.
    pool = state.extension[h.FIELD]
    children, matches = pool['children'], pool.get('matches', {})
    spare, seats, revenue, serving, cash = 0, 0, 0, 0, {}
    for city in cities:
        due = payroll.monthly_due(state, city)
        gold, grain = fiscal.floors(state, city, due=due)
        if not fiscal.enabled(state):
            gold, grain = 3 * due['gold'], 3 * due['grain']
        free = game.catalog.rules.city_officer_capacity - game._city_occupancy(state, city) - 2
        income = city_economy.monthly_income(game, city.id, state)
        revenue += income['gold']
        serving += sum(k in children or k in matches for k in city.roster.officer_ids)
        spare += income['gold'] * 3 // 4 - due['gold']
        seats += max(0, free)
        if free >= 2 and city.grain >= grain + 1000:
            cash[city.id] = city.gold - gold - 200
    # A small court can still plan for three dependants if it can cover pay.
    # Debutants remain in this envelope when they move from dependants to staff.
    family_room = max(3, revenue * 9 // (100 * payroll.CLERK_GOLD)) - serving
    return min(spare // payroll.CLERK_GOLD, seats, family_room), cash


def _choice(people, room, cash, leader):
    def affordable(a, kind):
        return cash.get(a['city'], 0) >= h.COSTS[kind] * (2 if a['wife'] else 1)

    women = [a for a in people if a['female']]
    pairs = []
    for a in people:
        if a.get('pool_only') or a['female'] or not affordable(a, 'internal'):
            continue
        for b in women:
            if abs(a['age'] - b['age']) <= 12 and room >= _future(b['age']) and b['key'] not in a.get('former', ()) and h._compatible(a, b):
                pairs.append((a, b))
    for a in women:
        if a.get('pool_only') or not affordable(a, 'internal'):
            continue
        for b in people:
            if (b.get('pool_only') and not b['female'] and abs(a['age']-b['age']) <= 12
                    and room >= _future(a['age']) and b['key'] not in a.get('former', ()) and h._compatible(a,b)):
                pairs.append((a,b))
    if pairs:
        return min(pairs, key=lambda p: (-p[0].get('bonds',{}).get(str(p[1]['key']),0),
                                         bool(p[1].get('pool_only')), p[0]['wife'], p[0]['key'] != leader,
                                         abs(p[0]['age'] - p[1]['age'])))
    # With no suitable local spouse, recruit only for a solvent household.
    eligible = [a for a in people if not a.get('pool_only') and affordable(a, 'seek')
                and room >= 1 + _future(a['age'] - (0 if a['female'] else 4))]
    if eligible:
        return min(eligible, key=lambda a: (a['key'] != leader, a['wife'], abs(a['age'] - 32))), None


def review(game, state):
    """One pass on the last turn of the month. Disjoint realms, one order each."""
    if h.FIELD not in state.extension or state.day != 21:
        return
    blocked, cooldown, former = set(), set(), {}
    if 'civic_affairs' in state.extension:
        from . import court_ai
        result = court_ai.review(game, state)
        if result is None:
            return
        blocked, cooldown, former = result
    debt = {r['owner'] for r in state.extension.get(payroll.FIELD, {}).get('shortfalls', {}).values()}
    realms = defaultdict(list)
    for city in state.cities.values():
        if city.owner not in ('neutral', state.player) and city.owner not in debt and city.owner not in blocked:
            realms[city.owner].append(city)
    # A realm already struggling to feed its towns has more urgent uses for books.
    accounts = state.extension.get('taxation', {}).get('cities', {})
    def hardship(city):
        account = accounts.get(city.id, {})
        return account.get('hungry') or account.get('unpaid') or account.get('debt')

    owners = {k for k in realms if civil_staff._seed(f'wedding:{state.seed}:{k}') % 12 + 1 == state.month
              and command_books.can_spend(state, k, 2) and not any(map(hardship, realms[k]))}
    if not owners:
        return
    pending, families = _reserves(game, state, owners)
    owners = {k for k in owners if families[k] < min(6, 1 + len(realms[k]) // 5)}
    if not owners:
        return
    candidates = defaultdict(list)
    for a in h._candidates(game, state, ai_owners=owners):
        if h.AGE <= a['age'] <= 41 and a['key'] not in cooldown:
            if a['key'] in former:
                a['former'] = former[a['key']]
            candidates[a['owner']].append(a)
    locations = h._locations(game)
    for owner in sorted(candidates):
        capacity, cash = _budget(game, state, realms[owner])
        room = capacity - pending[owner]
        if room < 1:
            continue
        choice = _choice(candidates[owner], room, cash, state.extension['leaders'].get(owner))
        if choice:
            a, b = choice
            h._marry(game, state, state.cities[a['city']], a, b, a['wife'], locations=locations)

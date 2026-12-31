"""Annual marriage review for AI realms in the optional family simulation."""
from functools import lru_cache
from collections import Counter, defaultdict

from . import diplomatic_terms as prices, transport_capacity
from . import city_economy, civil_staff, command_books, fiscal, households as h, payroll


def _future(age):
    # Planning allowance only. Never suppress an actual conception or delivery.
    # One prospective seat per full year under 35, then a smaller allowance.
    # Retain a seat for the open-ended, low-frequency band.
    return max(1, max(0, 35 - age) + (h.RATES[-1][0] - max(35, age) + 1) // 2)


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
            if active:
                # Keep the existing AI limit on high-frequency households.
                families[city.owner] += int(age < h.RATES[-1][0])
                pending[city.owner] += _future(age)
            pending[city.owner] += int('due' in pair)
    return pending, families


def _reserve(state, city, due):
    if fiscal.enabled(state):
        return fiscal.floors(state, city, due=due)
    return 3 * due['gold'], 3 * due['grain']


def _budget(game, state, cities, *, liquid=None):
    # Reserve municipal outlays as well as recurring wages and room for transfers.
    pool = state.extension[h.FIELD]
    children, matches = pool['children'], pool.get('matches', {})
    spare, seats, revenue, serving, cash = 0, 0, 0, 0, {}
    for city in cities:
        due = payroll.monthly_due(state, city)
        gold, grain = _reserve(state, city, due)
        free = game.catalog.rules.city_officer_capacity - game._city_occupancy(state, city) - 2
        income = city_economy.monthly_income(game, city.id, state)
        revenue += income['gold']
        serving += sum(k in children or k in matches for k in city.roster.officer_ids)
        spare += income['gold'] * 3 // 4 - due['gold']
        seats += max(0, free)
        if free >= 2 and city.grain >= grain + 1000:
            margin = city.gold - gold - 200
            cash[city.id] = margin
            if liquid is not None:
                liquid[city.id] = margin
                if 0 <= margin < 2 * h.COSTS['seek']:
                    loose = min(transport_capacity.current_grain(state, city), city.grain-grain-1000)
                    cash[city.id] = max(margin, loose // prices.wedding_grain(1))
    # A small court can still plan for three dependants if it can cover pay.
    # Debutants remain in this envelope when they move from dependants to staff.
    family_room = max(3, revenue * 9 // (100 * payroll.CLERK_GOLD)) - serving
    return min(spare // payroll.CLERK_GOLD, seats, family_room), cash


# Expected talent uses the same 100 aptitude outcomes and 17 offsets as
# households.abilities. Cache pure scalar inputs only, never an officer or a pair.
@lru_cache(maxsize=10201)
def expected(x, y):
    hi, lo = max(x, y), min(x, y)
    strong = 0 if hi < 85 else 95 if lo >= 85 else 80
    high, normal = (4*hi+lo+2)//5, (hi+lo+1)//2
    return sum(strong * max(80, min(100, high+d)) +
               (100-strong) * max(1, min(100, normal+d)) for d in range(-8, 9))


def _rated(state, person, ruler):
    key = person['key']
    if key in state.officers:
        officer = state.officers[key]
        values, loyalty = h._stats(officer), officer.loyalty
    else:
        values = [person['profile'].get(k, 50) for k in h.STATS]
        loyalty = 50
    return dict(person, values=values, total=sum(values), loyalty=loyalty,
                heir=ruler is not None and ruler in person['parents'])


def _forecast(a, b):
    return sum(expected(x, y) for x, y in zip(a['values'], b['values']))


def _merit(a, leader):
    return ((30 if a['key'] == leader else 20 if a.get('heir') else 0)
            + a.get('total', 250) / 20 + 0.15 * a.get('loyalty', 50))


def _priority(a, b, leader):
    # Pair means: 25 points for abilities, 15 loyalty, 40 child expectation,
    # 10 affinity. A ruler or direct child on either side adds a family bonus.
    forecast = _forecast(a, b) if 'values' in a and 'values' in b else 250 * 1700
    affinity = 50 + a.get('bonds', {}).get(str(b['key']), 0)
    return ((_merit(a, leader) + _merit(b, leader)) / 2 + 40 * forecast / (500*1700)
            + affinity / 10 - 5 * a['wife'] - 3 * bool(b.get('pool_only')))


def _choice(people, room, cash, leader):
    def affordable(a, kind):
        return cash.get(a['city'], 0) >= h.COSTS[kind] * (2 if a['wife'] else 1)

    women = [p for p in people if p['female'] and room >= _future(p['age'])]
    best = None
    for man in people:
        if man['female']:
            continue
        for woman in women:
            a, b = (woman, man) if man.get('pool_only') else (man, woman)
            if (a.get('pool_only') or not affordable(a, 'internal')
                    or abs(a['age'] - b['age']) > 12 or not h._compatible(a, b)):
                continue
            rank = (_priority(a, b, leader), -abs(a['age'] - b['age']))
            if best is None or rank > best[0]:
                best = rank, a, b
    if best:
        return best[1:]
    # With no suitable local spouse, recruit only for a solvent household.
    eligible = [a for a in people if not a.get('pool_only') and affordable(a, 'seek')
                and room >= 1 + _future(a['age'] - (0 if a['female'] else 4))]
    if eligible:
        return max(eligible, key=lambda a: (_merit(a, leader), not a['wife'], -abs(a['age'] - 32))), None


HIGH_FIVE = 350


def _domestic_rank(woman, man):
    tier = 2 if man['total'] < HIGH_FIVE else int(man['wife'])
    return (tier, -_forecast(woman, man), -man['total'], -man['loyalty'], str(man['key']))


def clerk_orders(game, state, *, candidates=None, stock=None, execute=False):
    """Plan with the current picker, or settle once when the player's orders close."""
    owner = state.player
    if owner not in state.extension['leaders'] or h.FIELD not in state.extension:
        return []
    people = state.extension.get('civil_staff', {}).get('people', {})
    families = state.extension[h.FIELD]

    def staff(key):
        # Children and generated spouses use the same clerk-NNNNNN identifier.
        return key in people and key not in families['children'] and key not in families.get('matches', {})

    if candidates is None:
        now = civil_staff.month_index(state)
        prospects = {key for key, row in people.items() if staff(key)
                     and row.get('gender') == 'female' and key in state.officers
                     and state.officers[key].faction_id == owner and civil_staff.age_at(row, now) >= 17}
        if not prospects or not prospects.difference(h._busy(state)):
            return []
        candidates = list(h._candidates(game, state, local=True))
    local = [p for p in candidates if p['owner'] == owner and not p.get('pool_only')
             and p['key'] in state.officers and not p.get('uncommissioned')]
    women = [p for p in local if p['female'] and p['age'] >= 17 and staff(p['key'])]
    if not women:
        return []
    men = [_rated(state, p, None) for p in local if not p['female']]
    fee = h.COSTS['internal']
    grain_fee = prices.wedding_grain(fee)
    books = command_books.remaining(state, owner)
    balances, proposals = {}, []
    locations = h._locations(game) if execute else None
    for p in sorted(women, key=lambda w: (-w['age'], w['key'])):
        woman = _rated(state, p, None)
        eligible = (m for m in men if (not m['wife'] or m['used'] < m['limit'])
                    and h._compatible(m, woman))
        man = min(eligible, key=lambda m: _domestic_rank(woman, m), default=None)
        if not man:
            proposals.append(dict(woman=p['name'], reason='partner'))
            continue
        city = state.cities[man['city']]
        if city.id not in balances:
            available = stock[city.id]['grain'] if stock is not None else transport_capacity.current_grain(state, city)
            gold, grain = _reserve(state, city, payroll.monthly_due(state, city))
            balances[city.id] = [city.gold-gold, min(available, city.grain-grain)]
        balance = balances[city.id]
        use_grain = balance[0] < fee
        reason = ('funds' if use_grain and balance[1] < grain_fee else
                  'books' if not books else 'ready')
        if not execute or reason != 'ready':
            proposals.append(dict(woman=p['name'], man=man['name'], city=city.id,
                                  secondary=man['wife'], reason=reason, gold=fee, grain=grain_fee,
                                  use_grain=use_grain, expected=round(_forecast(woman, man)/1700, 1)))
        if reason != 'ready':
            continue
        if execute:
            h._marry(game, state, city, man, woman, man['wife'], locations=locations, use_grain=use_grain)
        # Same-pass reservations apply to previews and execution alike.
        books -= 1
        balance[int(use_grain)] -= grain_fee if use_grain else fee
        if man['wife']:
            man['used'] += 1
        else:
            man['wife'] = True
    return proposals


def review(game, state):
    """One pass on the last turn of the month. One wedding order per eligible realm."""
    if h.FIELD not in state.extension or state.day != 21:
        return
    blocked, divorced = set(), set()
    if 'civic_affairs' in state.extension:
        from . import court_ai
        result = court_ai.review(game, state)
        if result is None:
            return
        blocked, divorced = result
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

    owners = {k for k in realms if (k in divorced or civil_staff._seed(f'wedding:{state.seed}:{k}') % 12 + 1 == state.month)
              and command_books.can_spend(state, k, 2) and not any(map(hardship, realms[k]))}
    if not owners:
        return
    pending, families = _reserves(game, state, owners)
    owners = {k for k in owners if families[k] < min(6, 1 + len(realms[k]) // 5)}
    if not owners:
        return
    candidates = defaultdict(list)
    for a in h._candidates(game, state, ai_owners=owners):
        if h.MIN_AGE[a['female']] <= a['age'] <= 41:
            ruler = state.extension['leaders'].get(a['owner'])
            candidates[a['owner']].append(_rated(state, a, h._identity(state, ruler)))
    locations = h._locations(game)
    for owner in sorted(candidates):
        liquid = {}
        capacity, cash = _budget(game, state, realms[owner], liquid=liquid)
        room = capacity - pending[owner]
        if room < 1:
            continue
        choice = _choice(candidates[owner], room, cash, state.extension['leaders'].get(owner))
        if choice:
            a, b = choice
            fee = h.COSTS['internal' if b else 'seek']
            h._marry(game, state, state.cities[a['city']], a, b, a['wife'], locations=locations,
                     use_grain=liquid[a['city']] < fee)

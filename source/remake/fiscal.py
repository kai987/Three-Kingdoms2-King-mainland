"""Optional stage 17 treasury and consolidation rules. Never create funds."""
from . import grain_rotation
from . import mining, payroll
from .errors import GameError

FIELD = 'fiscal_balance'
FEATURES = 3
# Only isolated observation processes lower this for paired trials.
RESERVE_PHASE = 3
MONTHS = 3
ROTATION_MONTHS = 12
ROTATION_PERCENT = 15
# Only geography is static. Actual host, ownership, project and roster are
# re-read on every quote, including two consecutive orders on the same day.
_SITES = {}
for _site, (*_, _epochs) in mining.SITES.items():
    for _, _key in _epochs:
        _SITES.setdefault(_key, set()).add(_site)


def enabled(state, phase=1):
    return state.extension.get(FIELD) in (1, 2, 3, 4) and FEATURES >= phase


def revised(state, phase=1):
    return state.extension.get(FIELD) in (2, 3, 4) and RESERVE_PHASE >= phase


def compatible(state, version):
    return type(version) is int and version in (1, 2, 3, 4) and (
        state.extension.get('taxation', {}).get('stage') == 5
        and (version < 3 or 'grain_market' in state.extension))


def enable(state, version):
    if not compatible(state, version):
        raise GameError('留俸與守備須啟用第十七階段賦役。')
    state.extension[FIELD] = version
    for row in state.extension['taxation']['cities'].values():
        initialize_receipt(state, row)
        if version >= 3:
            from . import grain_flow
            row['flow'] = grain_flow.receipt(state)


def initialize_receipt(state, row):
    row['stipend'] = {}
    if revised(state, 2):
        row['settlement'] = dict(paid=0, covered=0, issued=0)


def wages(workers, turns):
    # Assume no free labor. Each ten-day crew is billed in whole lots.
    return ((workers + 49) // 50) * turns


def deposit(state, city, job, workers):
    """After accepting a job, segregate only unworked shifts from usable cash."""
    if revised(state):
        amount = wages(workers, job['left'])
        if 'deposit' in job or city.gold < amount:
            raise ValueError('Invalid construction deposit')
        city.gold -= amount
        job['deposit'] = amount


def refund(city, job):
    city.gold += job.pop('deposit', 0)
    city.grain += job.pop('rations', 0)


def release(job, workers):
    """One staffed shift, before the remaining duration is reduced."""
    amount = wages(workers, 1)
    if job['deposit'] != amount * job['left']:
        raise ValueError('Invalid prepaid shift')
    if job['left'] == 1:
        del job['deposit']
    else:
        job['deposit'] -= amount
    return amount


def valid_deposit(state, job, active, workers):
    if revised(state) and active:
        return type(job.get('deposit')) is int and job['deposit'] == wages(workers, job['left'])
    return 'deposit' not in job


def paused_rations(state, city):
    """Maximum unused stores already returned by paused local construction."""
    from . import industry
    sites = (industry.pool(state) or {}).get('mining', {})
    amount = 0
    for key in _SITES.get(city.id, ()):
        site = sites.get(key)
        if site and site['city'] == city.id and not site['running'] and 'left' in site:
            amount += mining.project(key, site['level'])['grain'] * site['left']
    return amount


def commitments(state, city):
    """Outstanding transport wages and the balance of active local works."""
    from . import industry
    row = state.extension['taxation']['cities'][city.id]
    gold, grain = row['unpaid'], 0
    repair = row['project']
    if revised(state):
        # One month's buffer at the last observed transport headcount.
        gold += wages(row['shift'].get('transport', 0), 3)
    elif repair:
        gold += wages(repair['workers'], repair['left'])
    sites = (industry.pool(state) or {}).get('mining', {})
    for key in _SITES.get(city.id, ()):
        site = sites.get(key)
        if site and site['city'] == city.id and site['running'] and 'left' in site:
            spec = mining.project(key, site['level'])
            if not revised(state):
                gold += wages(spec['workers'], site['left'])
            if 'rations' not in site:
                grain += spec['grain'] * site['left']
    return gold, grain


def works_view(state, city):
    from . import industry
    row = state.extension['taxation']['cities'][city.id]
    mines = industry.pool(state)['mining']
    deposits = {k: mines[k]['deposit'] for k in sorted(_SITES.get(city.id, ()))
                if k in mines and mines[k]['city'] == city.id and 'deposit' in mines[k]}
    total = sum(deposits.values()) + row['project'].get('deposit', 0)
    reserved = {}
    if state.extension.get(FIELD) == 4:
        reserved['rations'] = sum(mines[k].get('rations', 0) for k in deposits)
    return dict(**reserved, deposit=total, sites=deposits, transport=wages(row['shift'].get('transport', 0), 3),
                monthsOfGrain=ROTATION_MONTHS, percent=ROTATION_PERCENT)


def floors(state, city, gold=0, grain=0, *, due=None):
    """A discretionary spending floor, not an account or an extra deduction."""
    if not enabled(state):
        return gold, grain
    if due is None:
        due = payroll.monthly_due(state, city)
    fees, rations = commitments(state, city)
    return (gold + MONTHS * due['gold'] + fees, grain + MONTHS * due['grain'] + rations)


def funded(state, city, spec, *, left=None, mine=True):
    if not enabled(state):
        return True
    turns = spec['turns'] if left is None else left
    gold, grain = floors(state, city, 100 if mine else 0, 500 if mine else 0)
    setup = spec['gold'] if left is None else 0
    available = city.grain
    if mine and state.extension.get(FIELD) == 4:
        from . import grain_security, strategic_granary
        if grain_security.enabled(state, 2):
            available = strategic_granary.available(state, city)
    return (city.gold >= gold + setup + wages(spec['workers'], turns)
            and available >= grain + spec['grain'] * turns)


def require_funding(state, city, spec, **options):
    if not funded(state, city, spec, **options):
        raise GameError('須先留足三個月官俸、欠薪及在建工程款，再備齊全期雇金與工糧。')


def districts(game, state, eligible):
    """Mutual active routes, current owners, no transit through a third party."""
    edges = {k: set() for k in eligible}
    for route in game._known_routes(state):
        a, b = route['from'], route['to']
        if (a in edges and b in edges and not route.get('one_way')
                and state.cities[a].owner == state.cities[b].owner):
            edges[a].add(b)
            edges[b].add(a)
    seen = set()
    for key in sorted(edges):
        if key in seen:
            continue
        group, stack = set(), [key]
        while stack:
            item = stack.pop()
            if item not in group:
                group.add(item)
                stack.extend(edges[item]-group)
        seen.update(group)
        yield sorted(group)


def _shares(keys, weights, amount):
    """Deterministic cumulative division. No remainder is lost or counted twice."""
    total = sum(weights.get(k, 0) for k in keys)
    prefix = paid = 0
    for k in keys:
        if weights.get(k, 0):
            prefix += weights[k]
            cumulative = amount * prefix // total
            yield k, cumulative-paid
            paid = cumulative


def family_pay(groups, state, accounts, offers, needs):
    # A household can collect the money portion locally at another treasury.
    # No supplies or spendable cash arrive at the officer's field posting.
    if not offers or not needs:
        return
    for keys in groups:
        amount = min(sum(offers.get(k,0) for k in keys), sum(needs.get(k,0) for k in keys))
        if not amount:
            continue
        for k, value in _shares(keys, offers, amount):
            state.cities[k].gold -= value
            accounts[k]['settlement']['paid'] = value
        for k, value in _shares(keys, needs, amount):
            accounts[k]['settlement']['covered'] = value


def in_kind(game, state):
    """Plan once under the existing month guard. Keep all grain local."""
    from . import city_economy, civil_staff, domestic, facilities, strategic_granary
    accounts = state.extension['taxation']['cities']
    shared = revised(state, 2)
    rotate = revised(state, 3)
    eligible, offers, needs = set(), {}, {}
    from . import city_revenue, grain_security
    clearing = grain_security.enabled(state)
    payrolls = {}
    civic_version = state.extension.get('civic_affairs', {}).get('version', 0)
    adaptive = civic_version >= 2
    consumption = {}
    garrison = None
    with strategic_granary.quote_commitments(state):
        for key, city in state.cities.items():
            row = accounts[key]
            initialize_receipt(state, row)
            if clearing:
                row['flow'].update(dict.fromkeys(grain_security.FIELDS, 0))
            if city.owner == 'neutral' or (shared and not civil_staff._active(game, state, city)):
                continue
            if not shared and not city.roster.officer_ids:
                continue
            due = payroll.monthly_due(state, city)
            if clearing:
                payrolls[key] = due
                if grain_security.enabled(state, 4):
                    # Secure next month's pay from real, unreserved civilian stocks.
                    target = due['gold']
                    if civic_version >= 4 and city.owner != state.player and target:
                        target += min(target, 100)
                    row['flow']['raised'] = city_revenue.fund_shortfall(state, city, target - city.gold)
            short = due['gold'] - city.gold
            hardship = row['debt'] or row['hungry'] or (row['history'] and row['history'][-1]['hungry'])
            if shared:
                eligible.add(key)
                if short > 0:
                    needs[key] = short
                elif not hardship:
                    policy = domestic.appointments(state, city.owner).get('policy', {})
                    keep = floors(state, city, max(100, policy.get('gold_floor', 0)), due=due)[0]
                    if city.gold > keep:
                        offers[key] = city.gold - keep
            if hardship or (short <= 0 and not (rotate and due['gold'])):
                continue
            if garrison is None:
                garrison = city_economy.garrison_grain(game, state)
            town = city_economy.town_level(game, state, key)
            population = state.extension['city_development']['cities'][key]['population']
            civilian = city_economy.civilian_grain(population, town, state=state)
            monthly = civilian + garrison.get(key, 0) + due['grain']
            if adaptive and short > 0:
                consumption[key] = monthly
            free = strategic_granary.available(state, city) - commitments(state, city)[1]
            if grain_rotation.ledger(state):
                free = min(free, grain_rotation.payable(state, city))
            spare = free - MONTHS * monthly
            if spare <= 0:
                continue
            batch = facilities._rule(game, 'trade_batch_grain')
            rate = facilities.market_rate(game, town, 'sell', state.month, state=state, city=key)
            # Emergency substitution can use the original three-month floor.
            # Regular grain pay may only use stocks above the annual buffer.
            credit = min(max(0, short), spare * rate // batch)
            if rotate:
                annual = max(0, free - ROTATION_MONTHS * monthly)
                allowance = min(due['gold'] * ROTATION_PERCENT // 100, annual * rate // batch)
                if allowance > credit:
                    extra = allowance - credit
                    row['settlement']['issued'] = extra
                    credit = allowance
            if credit:
                row['stipend'] = dict(gold=credit, grain=(credit * batch + rate - 1) // rate,
                                      batch=batch, rate=rate)
                if shared and short > 0:
                    needs[key] = max(0, short-credit)
    if shared:
        groups = districts(game, state, eligible)
        if clearing:
            groups = tuple(groups)
        family_pay(groups, state, accounts, offers, needs)
        if clearing:
            from . import realm_support
            if realm_support.enabled(state):
                realm_support.emergency_pay(state, groups, accounts, payrolls)
            grain_security.clearing(game, state, accounts, groups, payrolls, offers)
            if 'civic_affairs' in state.extension:
                from . import civic_affairs
                civic_affairs.bridge(state, accounts, payrolls)
                if consumption:
                    civic_affairs.seasonal_pay(game, state, accounts, payrolls, consumption, groups)
                if civic_version >= 3:
                    from . import local_finance
                    if civic_version == 4:
                        local_finance.district_sales(state, accounts, payrolls, groups)
                    local_finance.settle(game, state, accounts, payrolls, groups, garrison)
                    if civic_version == 4:
                        local_finance.family_rations(game, state, accounts, payrolls, groups, garrison)


def check_stipend(row, check):
    payment = row['stipend']
    check(type(payment) is dict and (not payment or (
        set(payment) == {'gold','grain','batch','rate'}
        and all(type(n) is int and n > 0 for n in payment.values())
        and payment['grain'] == (payment['gold'] * payment['batch'] + payment['rate'] - 1) // payment['rate'])))

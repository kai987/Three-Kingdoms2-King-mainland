"""Optional stage 17 treasury and consolidation rules. Never create funds."""
from . import mining, payroll
from .errors import GameError

FIELD = 'fiscal_balance'
FEATURES = 3
MONTHS = 3
# Only geography is static. Actual host, ownership, project and roster are
# re-read on every quote, including two consecutive orders on the same day.
_SITES = {}
for _site, (*_, _epochs) in mining.SITES.items():
    for _, _key in _epochs:
        _SITES.setdefault(_key, set()).add(_site)


def enabled(state, phase=1):
    return state.extension.get(FIELD) == 1 and FEATURES >= phase


def compatible(state, version):
    return type(version) is int and version == 1 and state.extension.get('taxation', {}).get('stage') == 5


def enable(state, version):
    if not compatible(state, version):
        raise GameError('留俸與守備須啟用第十七階段賦役。')
    state.extension[FIELD] = version
    for row in state.extension['taxation']['cities'].values():
        row['stipend'] = {}


def wages(workers, turns):
    # Assume no free labor. Each ten-day crew is billed in whole lots.
    return ((workers + 49) // 50) * turns


def commitments(state, city):
    """Outstanding transport wages and the balance of active local works."""
    from . import industry
    row = state.extension['taxation']['cities'][city.id]
    gold, grain = row['unpaid'], 0
    repair = row['project']
    if repair:
        gold += wages(repair['workers'], repair['left'])
    sites = (industry.pool(state) or {}).get('mining', {})
    for key in _SITES.get(city.id, ()):
        site = sites.get(key)
        if site and site['city'] == city.id and site['running'] and 'left' in site:
            spec = mining.project(key, site['level'])
            gold += wages(spec['workers'], site['left'])
            grain += spec['grain'] * site['left']
    return gold, grain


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
    return (city.gold >= gold + setup + wages(spec['workers'], turns)
            and city.grain >= grain + spec['grain'] * turns)


def require_funding(state, city, spec, **options):
    if not funded(state, city, spec, **options):
        raise GameError('須先留足三個月官俸、欠薪及在建工程款，再備齊全期雇金與工糧。')


def in_kind(game, state):
    """One monthly snapshot immediately before payroll. All debits are local.

    A quote expires on any change to stock, commitments, roster or ownership.
    Payroll changes only the city being paid. Do not sell to the market, mint
    cash or spend grain already committed to military and civilian consumption.
    """
    from . import city_economy, facilities, strategic_granary
    accounts = state.extension['taxation']['cities']
    garrison = None
    with strategic_granary.quote_commitments(state):
        for key, city in state.cities.items():
            row = accounts[key]
            row['stipend'] = {}
            if city.owner == 'neutral' or not city.roster.officer_ids:
                continue
            due = payroll.monthly_due(state, city)
            short = due['gold'] - city.gold
            if (short <= 0 or row['debt'] or row['hungry']
                    or (row['history'] and row['history'][-1]['hungry'])):
                continue
            if garrison is None:
                garrison = city_economy.garrison_grain(game, state)
            town = city_economy.town_level(game, state, key)
            population = state.extension['city_development']['cities'][key]['population']
            monthly = city_economy.civilian_grain(population, town, state=state) + garrison.get(key, 0)
            keep = MONTHS * (monthly + due['grain']) + commitments(state, city)[1]
            spare = strategic_granary.available(state, city) - keep
            if spare <= 0:
                continue
            batch = facilities._rule(game, 'trade_batch_grain')
            rate = facilities.market_rate(game, town, 'sell', state.month, state=state, city=key)
            credit = min(short, spare * rate // batch)
            if credit:
                row['stipend'] = dict(gold=credit, grain=(credit * batch + rate - 1) // rate,
                                      batch=batch, rate=rate)


def check_stipend(row, check):
    payment = row['stipend']
    check(type(payment) is dict and (not payment or (
        set(payment) == {'gold','grain','batch','rate'}
        and all(type(n) is int and n > 0 for n in payment.values())
        and payment['grain'] == (payment['gold'] * payment['batch'] + payment['rate'] - 1) // payment['rate'])))

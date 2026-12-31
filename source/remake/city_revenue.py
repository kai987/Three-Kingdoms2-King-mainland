"""City receipts. Output creates taxable local work once, stock is never income."""
from . import operations, command_books, industry, mining, strategy
from .errors import GameError

FIELD = 'city_revenue'
SERVICES = ('mine', 'salt', 'craft', 'rural', 'transport')
COUNTERS = (*SERVICES, 'local', 'exports', 'contracts', 'batches')
# The urban market only buys civilian goods. Prices and demand are game parameters.
CIVILIAN = ('timber', 'silk', 'tea', 'hide', 'rattan', 'spice', 'tools', 'rope',
            'brocade', *mining.SALTS, 'coal', 'iron', 'copper', 'tin', 'lead', 'bronze',
            'iron_ore', 'copper_ore', 'tin_ore', 'lead_ore', 'gold_ore', 'silver_ore')
PRICES = {good: industry.PRICE[good]*2//3 for good in CIVILIAN}


def period(state):
    return state.year*12+state.month


def enable(state, version):
    industry.require(type(version) is int and version == 1 and
                     (industry.pool(state) or {}).get('stage') == 8, '市稅試行需要礦冶與鹽業。')
    state.extension[FIELD] = dict(version=1, month=period(state), cities={})
    for key, row in state.extension['city_development']['cities'].items():
        # Legacy events and saves expect this slot. Only the baseline retains
        # the scenario value. The live slot no longer represents development.
        row['industry'] = 0
        register(state, key)


def register(state, key):
    cities = state.extension[FIELD]['cities']
    owner = state.cities[key].owner
    row = cities.get(key)
    if not row or row['owner'] != owner:
        # Changing hands does not restore local purchasing power. The conqueror
        # receives neither the old ruler's receipts nor its unsettled taxes.
        used = row['used'] if row else 0
        cities[key] = row = dict(owner=owner, used=used, current=dict.fromkeys(COUNTERS, 0), previous={})
    return row


def produced(state, key, good, count=1):
    """Small local processing/service levy, never the selling price of the output."""
    if FIELD not in state.extension:
        return
    group = ('salt' if good in mining.SALTS else 'mine' if good in mining.COST else
             'craft' if good in industry.RECIPES or good in strategy.HULLS else 'rural')
    amount = min(3, (industry.PRICE[good]+9)//10)
    register(state,key)['current'][group] += amount*count


def delivered(state, order, cash, freight):
    """Record the actual foreign settlement. Never credit the principal here."""
    if FIELD not in state.extension or order['seller']==order['buyer']:
        return
    source = order['source']
    if state.cities[source].owner != order['seller']:
        return
    current = register(state,source)['current']
    if order.get('cargo') and state.extension.get('taxation',{}).get('stage')==5:
        from . import tax_service
        tax_service.proceeds(state,state.cities[source],order['cargo'][0]['good'],cash)
    current['exports'] += cash
    current['contracts'] += 1
    # Local handling services follow paid freight, not the gross value of
    # both legs of barter. Even the minimum cannot exceed the freight.
    current['transport'] += (freight+2)//3


def tax_ceiling(state, key, base):
    # In a cash crisis collect a larger share of already realised local
    # services, never levy the goods' value or tax a hypothetical delivery.
    if state.extension.get('civic_affairs', {}).get('version') == 4:
        city = state.cities[key]
        if city.owner not in ('neutral', state.player) and city.gold < base * 2:
            from . import local_finance
            return base if local_finance.crowded_arrears(state, city) else base // 2
    return base // 4


def assessment(state, key, base):
    account = state.extension[FIELD]['cities'].get(key)
    from . import han_autonomy
    if not account or account['owner'] != state.cities[key].owner or not han_autonomy.inhabited(state,key):
        return 0
    return min(tax_ceiling(state, key, base), sum(account['current'][k] for k in SERVICES))


def income(state, key, base, date, report):
    # No extrapolation of this month's completed work into future forecasts.
    if not state or FIELD not in state.extension or date != (state.year,state.month):
        return base
    tax = assessment(state,key,base)
    if report is not None:
        report.update(details(state,key,base,tax))
    return base + tax


def close(state, incomes):
    """Only _monthly_calendar calls this, after regular incomes are credited."""
    pool = state.extension[FIELD]
    if pool['month']+1 != period(state):
        raise ValueError('City revenue already closed or missing period')
    for key, row in pool['cities'].items():
        if key in incomes:
            row['previous'] = dict(row['current'], gold=incomes[key]['gold'])
        else:
            row['previous'] = {}
        row.update(used=0, current=dict.fromkeys(COUNTERS,0))
    market = industry.pool(state).get('market')
    if market:
        market['spent'].clear()
    pool['month'] = period(state)


def capacity(state, key):
    people = state.extension['city_development']['cities'][key]['population']
    return min(6,(people+9999)//10000)


def purchasing_power(state, key):
    # Local sales and private shipments draw from the same monthly purse.
    # A change of ownership cannot refresh the market's spent allowance.
    row = state.extension[FIELD]['cities'][key]
    receipts = row['previous'].get('gold', 0)
    per_slot = 25 + 5*(receipts >= 150) + 5*(receipts >= 400)
    spent = industry.pool(state)['market']['spent'].get(key, 0)
    return max(0, capacity(state, key)*per_slot - spent)


def choices(state, city, *, automated=False):
    """Read a single local warehouse, never scan routes or other cities."""
    key = city.id
    row = state.extension[FIELD]['cities'][key]
    if row['owner'] != city.owner or city.owner=='neutral' or row['used']>=capacity(state,key):
        return {}
    p = industry.pool(state)
    town = p['towns'][key]
    limit = purchasing_power(state, key) if 'market' in p else 100_000_000
    offers = {}
    for good,n in sorted(town['stock'].items()):
        if good not in PRICES or PRICES[good]>limit or city.gold+PRICES[good]>100_000_000:
            continue
        reserve = industry.policy(town,good)['reserve']
        if n>max(reserve, 4 if automated else 0):
            offers[good] = PRICES[good]
    return offers


def sell(state, city, good):
    prices = choices(state,city)
    if type(good) is not str or good not in prices:
        raise GameError('民市無餘額、庫存不足或未達自留量。')
    command_books.spend(state,city,'strategy')
    return _post_sale(state, city, good, prices[good])


def _post_sale(state, city, good, price):
    industry.change(industry.pool(state)['towns'][city.id],good,-1)
    row = register(state,city.id)
    row['used'] += 1
    if 'market' in industry.pool(state):
        from . import civilian_market
        civilian_market.absorb(industry.pool(state), city.id, good)
        industry.count(industry.pool(state)['market'], 'spent', city.id, price)
    row['current']['local'] += price
    row['current']['batches'] += 1
    city.gold += price
    from . import tax_service
    tax_service.proceeds(state,city,good,price)
    return price


def fund_shortfall(state, city, gap):
    # A single monthly sale, subject to the same limited local demand, posted
    # prices and export reserves as the ordinary city market.
    town = industry.pool(state)['towns'][city.id]
    if gap <= 0 or not operations.allowed(state,city,'payroll'):
        return 0
    offers = choices(state, city)
    slots = capacity(state, city.id) - state.extension[FIELD]['cities'][city.id]['used']
    income = 0
    for good in sorted(offers, key=offers.get, reverse=True):
        protected = max(1, industry.policy(town, good)['reserve'])
        count = min(slots, town['stock'].get(good, 0) - protected)
        for _ in range(count):
            if 'market' in industry.pool(state) and offers[good] > purchasing_power(state, city.id):
                break
            income += _post_sale(state, city, good, offers[good])
            operations.record_sale(state,city,'payroll',good)
            slots -= 1
            if not slots or income >= gap:
                return income
    return income


def surplus(state, city):
    if not operations.allowed(state,city,'market'):
        return 0
    offers = choices(state,city,automated=True)
    if not offers:
        return 0
    good = max(offers,key=offers.get)
    price = sell(state,city,good)
    operations.record_sale(state,city,'market',good)
    return price


def details(state, key, base, tax):
    # The household quote has already passed through city and weather damage.
    city = state.cities[key]
    row = state.extension[FIELD]['cities'][key]
    from . import han_autonomy
    return dict(households=base if han_autonomy.inhabited(state,key) else 0, tax=tax, ceiling=tax_ceiling(state, key, base),
                demand=capacity(state,key), used=row['used'],
                offers=choices(state,city) if city.owner==state.player else {})


def validate(state):
    def check(ok):
        if not ok:
            raise ValueError('Invalid city market ledger')

    data = state.extension[FIELD]
    check(type(data) is dict and set(data)=={'version','cities','month'} and
          industry.natural(data['version'],1,1) and (industry.pool(state) or {}).get('stage')==8 and
          industry.natural(data['month'],period(state),period(state)) and
          type(data['cities']) is dict and data['cities'].keys()==state.cities.keys())
    for key,r in data['cities'].items():
        check(type(r) is dict and set(r)=={'owner','current','previous','used'}
              and r['owner']==state.cities[key].owner and industry.natural(r['used'],0,6)
              and state.extension['city_development']['cities'][key]['industry']==0)
        for name in ('current','previous'):
            log = r[name]
            check(type(log) is dict)
            if name=='previous' and not log:
                continue
            check(set(log)==set(COUNTERS).union({'gold'} if name=='previous' else ())
                  and all(industry.natural(n) for n in log.values())
                  and log['batches'] <= (r['used'] if name=='current' else 6)
                  and log['batches']*min(PRICES.values()) <= log['local'] <= log['batches']*max(PRICES.values())
                  and (log['contracts'] > 0 or log['exports'] == 0 and (not log['transport'] or 'market' in industry.pool(state))))

"""Market v2. Food relief uses physical freight, never a grain grant."""
from collections import Counter
from fractions import Fraction

from . import (agriculture, cattle_routes, city_economy, city_revenue, civilian_market,
               facilities, fiscal, grain_delivery, grain_market, grain_rotation, industry,
               merchandise, operations, payroll, winter_supply, workforce)

UNIT = grain_delivery.SIZE
MAX_LOTS = 30
AUTUMN = (9, 10, 11)
WINTER = (12, 1, 2)


def forecast(state, city, meal, market):
    """Target two months of meals, three in winter, four before winter.

    Include private stock but credit just one routine refill. It cannot all
    be eaten today and the next month's harvest or tax income is uncertain.
    """
    need = meal.get('need', 0)
    if not need:
        return 0, 0
    turns = 12 if state.month in AUTUMN else 9 if state.month in WINTER else 6
    stock = city.grain + market['stock']
    return stock // need, turns * need - stock - market['monthly_supply']


def offer(state, city, town, meal, account, fronts, ledger, p, batch):
    if (account['debt'] or account['flow']['due'] or account['hungry'] or
            meal.get('missing') or not meal.get('need') or
            account['history'] and account['history'][-1]['hungry']):
        return 0
    if city.owner == state.player and ('grain' not in town['exports'] or
                                       not operations.allowed(state, city, 'market')):
        return 0
    mode = grain_rotation.policy(state, city.id) if grain_rotation.ledger(state) else ''
    if mode == 'manual' or not operations.allowed(state, city, 'grain'):
        return 0
    months = 36 if city.id in fronts else 24 if mode == 'reserve' else 12
    monthly = 3 * meal['need']
    if city.grain < 500 + months * monthly + 4 * UNIT:
        return 0
    monthly += payroll.monthly_due(state, city)['grain']
    stock = ledger(city)
    spare = stock['free'] - fiscal.commitments(state, city)[1] - 500 - months * monthly
    lots = min(stock['lots'], spare // UNIT, MAX_LOTS - town['used'].get('grain', 0))
    if lots < 4:
        return 0
    hands = workforce.free(state, p, city.id, batch)
    return min(lots, (hands - workforce.shipment(0)) // 5)


def match(game, state, p, batch):
    """Once per industry shift, before discretionary purchases.

    Every chosen city leaves the panel. No second quote depends on a
    changed inventory, worker, export quota or destination balance.
    """
    live = [c for c in state.cities.values() if c.owner != 'neutral']
    meals = state.extension['food']['cities']
    accounts = state.extension['taxation']['cities']
    demand = []
    for city in live:
        key = city.id
        market = grain_market.row(state, key)
        if not market:
            continue
        turns, gap = forecast(state, city, meals[key]['meal'], market)
        if gap >= 4 * UNIT:
            demand.append((turns, -gap, key))
    used = set()
    if not demand:
        return used
    private = Counter()
    for r in p['orders']:
        if 'private' in r and not r['returning'] and r['cargo'][0]['good'] == 'grain':
            private[r['target']] += r['cargo'][0]['amount'] * UNIT
    fronts = winter_supply.threatened(state)
    rates = {}

    def rate(city, side):
        pair = city.id, side
        if pair not in rates:
            town = city_economy.town_level(game, state, city.id)
            price = facilities.market_rate(game, town, side, state.month, state=state, city=city.id)
            rates[pair] = grain_rotation.discount(state, city, price) if side == 'sell' else price
        return rates[pair]

    with agriculture.reading_duty(game, state):
        ledger = grain_delivery.snapshot(game, state, p)
        supply = {}
        for c in live:
            k = c.id
            n = offer(state, c, p['towns'][k], meals[k]['meal'], accounts[k], fronts, ledger, p, batch)
            if n >= 4:
                supply[k] = n
        if not supply:
            return used
        unit = facilities._rule(game, 'trade_batch_grain')
        for turns, negative, key in sorted(demand):
            if key in used:
                continue
            city = state.cities[key]
            book = ledger(city)
            lots = (-negative - book['incoming'] - private[key]) // UNIT
            if lots < 4:
                continue
            account = accounts[key]
            cash = 0
            if (operations.allowed(state, city, 'grain') and not account['flow']['due'] and
                    not account['debt'] and (not grain_rotation.ledger(state)
                                             or grain_rotation.policy(state, key) != 'manual')):
                cash = max(0, city.gold - fiscal.floors(state, city)[0])
            row = state.extension[city_revenue.FIELD]['cities'][key]
            power = 0
            if row['owner'] == city.owner and row['used'] < city_revenue.capacity(state, key):
                power = city_revenue.purchasing_power(state, key)
            if not cash and not power:
                continue
            net = merchandise.graph(game, state, city.owner, 'grain')
            paths = cattle_routes.search(game, state, key, net)
            best = None
            # Wholesale lots use the market's grain denomination. A caravan
            # still has to provide the full crew for every 100 grain loaded.
            retail = rate(city, 'buy') * (200 if turns < 3 else 150)
            room = grain_market.available(state, key, 'sell') - private[key]
            for src in sorted((supply.keys() & paths.keys()) - used):
                seller = state.cities[src]
                foreign = seller.owner != city.owner
                n = min(lots, supply[src])
                if foreign:
                    if not cattle_routes.terms(state, city.owner, seller.owner, net):
                        continue
                    town = p['towns'][src]
                    if 'grain' in town['exports']:
                        n = min(n, merchandise.quota(p, seller, city.owner, 'grain'))
                        if industry.policy(town, 'grain')['profit']:
                            continue
                if n < 4:
                    continue
                price = rate(seller, 'sell')
                for path in paths[src]:
                    fair = cattle_routes.privileged(state, path[0])
                    for public in (True, False):
                        if public:
                            amount = min(n, book['room'] // UNIT)
                            if cash <= 5 or not amount:
                                continue
                        else:
                            amount = min(n, room // UNIT, power * 100 * unit // (retail * UNIT))
                        if amount < 4:
                            continue
                        days, fee = cattle_routes.cost(path, Fraction(3 * amount * UNIT, 2 * unit), fair)
                        if days > 60 or fee > cattle_routes.MAX_COST:
                            continue
                        cost = (price * amount * UNIT + unit - 1) // unit if foreign or not public else 0
                        bill = None
                        if seller.gold + cost > 100_000_000:
                            continue
                        if public:
                            if cost + fee + 5 > cash:
                                continue
                        else:
                            value = (retail * amount * UNIT + 100 * unit - 1) // (100 * unit)
                            bill = civilian_market.terms(cost, value, fee, days, foreign, len(path))
                            if bill['margin'] <= 0:
                                continue
                        rank = (max(0, days - turns * 10), foreign, -amount, not public, cost + fee, days, src)
                        if best is None or rank < best[0]:
                            best = rank, (fee, days, path, fair), cost, amount, bill
            if best:
                rank, path, cost, amount, bill = best
                src = rank[-1]
                leg = merchandise.consignment(path, 'grain', amount)
                bid = dict(source=src, target=key, good='grain', amount=amount, cash=cost,
                           fee=leg['fee'], cargo=[leg])
                if bill:
                    merchandise.dispatch(state, p, bid, private=bill, private_batch=batch)
                else:
                    merchandise.dispatch(state, p, bid, escort=True, routine_batch=batch)
                batch.field[src]['merchants'] += workforce.shipment(amount)
                used.update((src, key))
                if len(used) >= 6:
                    break
    return used

"""Regional demand, private consumption and physical, prepaid merchant consignments.

Game balance parameters, in batches and gold. Never reroll a quote or reserve
money on a read. Only the industry's once-per-turn commit matches merchants.
"""
from collections import defaultdict

from . import (agriculture, cattle_freight, cattle_routes, city_revenue, fiscal,
               industry, mining, operations, public_works, regional_hazards, strategy, workforce)

FIELD = 'civilian_market'
SALTS = ('salt', *mining.SALTS)
TEXTILES = ('silk', 'brocade')
DAILY = ('tea', 'spice', *TEXTILES, *SALTS, 'hide', 'rattan', 'timber', 'rope', 'tools')
RELIEF = {'timber', 'tools', 'iron', 'rope', *SALTS, 'dried_meat', 'dried_fish'}
SUPPLIES = RELIEF | industry.ARMS | industry.MACHINES | {'hide', 'rattan'}
STATS = ('sent', 'arrived', 'returned', 'consumed', 'retail', 'margin', 'duty', 'risk', 'loss')
MAX_DAYS = 90


def enable(state, version):
    industry.require(industry.natural(version, 1, 2) and city_revenue.FIELD in state.extension
                     and state.extension.get('fiscal_balance') == 4 and 'grain_delivery' in state.extension)
    industry.pool(state)['market'] = dict(version=version, pantry={}, spent={}, stats=dict.fromkeys(STATS, 0))


def climate(game, state, city):
    key = city.id
    revenue = state.extension[city_revenue.FIELD]['cities'][key]
    pop = state.extension['city_development']['cities'][key]['population']
    memo = agriculture.batch_cache(game,state)
    if 'market_absent' not in memo:
        from . import city_economy
        memo['market_absent'] = city_economy.absent_troops(game, state)
    army = city.reserves + sum(state.officers[i].troops for i in city.roster.officer_ids
                               if i not in memo['market_absent'] and state.officers[i].alive)
    income = revenue['previous'].get('gold', 0)
    tax = state.extension['taxation']['cities'][key]
    meal = state.extension.get('food', {}).get('cities', {}).get(key, {}).get('meal', {})
    town = industry.pool(state)['towns'][key]
    project = public_works.active(state, key) or key in state.extension['agriculture']['projects']
    damage = state.extension.get('facilities', {}).get('cities', {}).get(key, {}).get('damage', 0)
    distress = bool(tax.get('hungry') or meal.get('missing') or damage or
                    regional_hazards.current(state).get(key))
    # A marching attack on this district excludes its routes altogether. A
    # mobilized realm can still obtain supplies from non-belligerent partners.
    return dict(people=min(4, (pop+39999)//40000), army=min(4, (army+5999)//6000),
                wealth=int(income >= 150)+int(income >= 400), workshop=town['level'],
                yard=town['yard'], project=bool(project or damage), distress=distress,
                winter=state.month in (11, 12, 1, 2), harvest=state.month in (8, 9, 10),
                port=bool(state.extension.get('food', {}).get('cities', {}).get(key, {}).get('level')),
                officers=len(city.roster.officer_ids))


def target(ctx, good):
    """Desired total stock, before inventory and incoming orders."""
    n, w, troops = ctx['people'], ctx['wealth'], ctx['army']
    plant, yard = ctx['workshop'], ctx['yard']
    works = 2*ctx['project']
    if good in strategy.HULLS:
        return int(bool(yard))
    if good in SALTS:
        return n + ctx['port'] + ctx['harvest'] + ctx['distress']
    if good in TEXTILES:
        return n + w + int(ctx['officers'] >= 5) + ctx['winter']
    if good in ('tea', 'spice'):
        return n + w + int(not ctx['winter'] and good == 'tea')
    if good in ('dried_meat', 'dried_fish', 'livestock'):
        return n + troops + 2*ctx['winter'] + 2*ctx['distress']
    if good in ('timber', 'iron', 'rope'):
        return 1 + works + min(2, plant) + min(2, yard) + int(troops >= 2)
    if good == 'tools':
        return n + works + int(not ctx['winter'])
    if good in ('hide', 'rattan'):
        return 1 + plant + int(troops >= 2) + int(good == 'hide' and ctx['winter'])
    if good in industry.ARMS or good in industry.MACHINES:
        return min(4, troops + int(good in industry.MACHINES and bool(works)))
    if good in mining.COST:
        return 2*plant + int(bool(plant) and good in ('coal', 'iron_ore'))
    return 1 + w + plant  # bullion, coinage and finished metals


def supply(p, key, good, holds):
    town = p['towns'][key]
    pantry = p['market']['pantry'].get(key, {})
    # The same cargo reserves return room at origin. Only inbound goods
    # count toward demand. Callers supply a directed incoming index.
    return sum(industry.stock(town, g) + pantry.get(g, 0) + holds.get((key, g), 0)
               for g in (SALTS if good in SALTS else (good,)))


def incoming(p):
    holds = defaultdict(int)
    for r in p['orders']:
        for leg in r['cargo']:
            holds[leg['from' if r['returning'] else 'to'], leg['good']] += leg['amount']
    return holds


def factor(ctx, good, have, war=False):
    want = target(ctx, good)
    if have >= want + max(2, want):
        return 60
    if have > want:
        return 80
    if have == want:
        return 100
    relief = ctx['distress'] and good in RELIEF
    military = war and good in SUPPLIES
    if relief or military:
        return 220 if relief and military else 200 if have == 0 else 180
    return 150 if have*2 < want else 120


def scaled(base, percent):
    return max(1, (base*percent+50)//100)


def rates(state, p, city, ctx, holds, wars):
    return {g:factor(ctx, g, supply(p, city.id, g, holds), city.owner in wars)
            for g in industry.goods(p) if g != 'grain'}


def budget(state, city):
    account = state.extension['taxation']['cities'][city.id]
    if any(account.get(k) for k in ('debt', 'hungry', 'unpaid')):
        return 0
    reserved, grain = fiscal.floors(state, city)
    if city.grain < grain+2500:
        return 0
    from . import domestic
    floor = max(500, domestic.appointments(state, city.owner)['policy']['gold_floor'])
    return max(0, min(city.gold//10, city.gold-floor-reserved))


def absorb(p, key, good):
    # An actual retail purchase creates household inventory, never free
    # government stock. A consumed batch can create demand again next month.
    if good in DAILY:
        stock = p['market']['pantry'].setdefault(key, {})
        stock[good] = stock.get(good, 0)+1


def consume(state, market):
    for key, stock in list(market['pantry'].items()):
        c = state.cities[key]
        pop = state.extension['city_development']['cities'][key]['population']
        if not pop or c.owner == 'neutral':
            continue
        for good, n in list(stock.items()):
            interval = (3 if good in SALTS or good == 'tea' else
                        6 if good in TEXTILES or good == 'spice' else 9)
            if pop >= 80000:
                interval = max(2, interval//2)
            if (state.turn+sum(map(ord, key))) % interval == 0:
                market['stats']['consumed'] += 1
                if n == 1:
                    del stock[good]
                else:
                    stock[good] -= 1
        if not stock:
            del market['pantry'][key]


def terms(price, retail, fee, days, foreign, legs):
    duty = (price+19)//20 if foreign else 0
    risk = (days+29)//30 + (legs-1)//2
    loss = (price*days+999)//1000
    margin = retail-price-fee-duty-risk-loss
    return dict(retail=retail, duty=duty, risk=risk, loss=loss, margin=margin)


def match(game, state, p, batch):
    """Rotate a bounded panel of buyers each turn. Rank actual landed profits.

    Working indexes live for this pass only. Dispatch consumes one source,
    one destination, one quota and one crew. No city participates twice.
    """
    from . import merchandise
    market = p['market']
    consume(state, market)
    used = set()
    if market['version'] == 2:
        from . import grain_caravans
        used = grain_caravans.match(game, state, p, batch)
    cutoff = len(used) + 4
    live = sorted(k for k, c in state.cities.items() if c.owner != 'neutral')
    if len(live) < 2:
        return
    sources = defaultdict(list)
    for key in live:
        city, town = state.cities[key], p['towns'][key]
        for good, units in town['stock'].items():
            if units <= 1 or good not in DAILY:
                continue
            policy = industry.policy(town, good)
            if city.owner == state.player and (good not in town['exports'] or
                                               not operations.allowed(state, city, 'market')):
                continue
            if units > policy['reserve'] and town['used'].get(good, 0) < policy['limit']:
                sources[good].append(city)
    if not sources:
        return
    holds, reserved = incoming(p), industry.incoming(p)
    start = (state.turn-1)*4 % len(live)
    contexts, hands, prices = {}, {}, {}

    def context(city):
        if city.id not in contexts:
            contexts[city.id] = climate(game, state, city)
        return contexts[city.id]

    def ready(city, good):
        if city.id not in hands:
            hands[city.id] = workforce.free(state, p, city.id, batch) >= workforce.shipment(1)
        if not hands[city.id]:
            return False
        if good in ('timber', 'tools', 'rope') and context(city)['project']:
            return False
        return True

    with agriculture.reading_duty(game, state):
        for key in (live[start:]+live[:start])[:4]:
            if key in used:
                continue
            buyer = state.cities[key]
            row = state.extension[city_revenue.FIELD]['cities'][key]
            slots = city_revenue.capacity(state, key)
            if row['used'] >= slots or row['owner'] != buyer.owner:
                continue
            ctx = context(buyer)
            power = city_revenue.purchasing_power(state, key)
            if power < 10:
                continue
            net = cattle_routes.network(game, state, buyer.owner)
            best = None
            wars = {f for pair in net.conflicts for f in pair}
            for good in sorted(sources):
                have = supply(p, key, good, holds)
                demand = factor(ctx, good, have, buyer.owner in wars)
                if demand <= 100 or good in industry.materials(8, key) or industry.room(p,key,good,reserved)<1:
                    continue
                retail = scaled(industry.PRICE[good], demand)
                if retail > power:
                    continue
                for seller in sources[good]:
                    src = seller.id
                    if src == key or src in used:
                        continue
                    foreign = seller.owner != buyer.owner
                    if foreign and not cattle_routes.terms(state, buyer.owner, seller.owner, net):
                        continue
                    if not foreign and good in p['towns'][src]['exports']:
                        continue
                    if not merchandise.quota(p, seller, buyer.owner, good) or not ready(seller, good):
                        continue
                    if (src, good) not in prices:
                        local = context(seller)
                        qty = supply(p, src, good, holds)
                        prices[src, good] = scaled(industry.PRICE[good], factor(local, good, qty, seller.owner in wars))
                    price = prices[src, good]
                    policy = industry.policy(p['towns'][src], good)
                    if price+2 >= retail or (policy['profit'] and
                                              price-merchandise.estimate(good, 8) < policy['profit']):
                        continue
                    if seller.gold+price > 100_000_000:
                        continue
                    for path in merchandise.paths(game,state,buyer.owner,src,key,good,1):
                        fee, days, legs, _ = path
                        if days > MAX_DAYS:
                            continue
                        bill = terms(price, retail, fee, days, foreign, len(legs))
                        if bill['margin'] <= 0:
                            continue
                        rank = (bill['margin'], foreign, -days, src, good)
                        if best is None or rank > best[0]:
                            best = rank, seller, path, price, bill
            if best:
                rank, seller, path, price, bill = best
                g = rank[-1]
                leg = merchandise.consignment(path,g,1)
                bid = dict(source=seller.id, target=key, good=g, amount=1, cash=price,
                           fee=leg['fee'], cargo=[leg])
                merchandise.dispatch(state,p,bid,private=bill,private_batch=batch)
                batch.field[seller.id]['merchants'] += workforce.shipment(1)
                used.update((key, seller.id))
                if len(used) == cutoff:
                    break


def reserve(state, p, buyer, bill):
    market = p['market']
    row = city_revenue.register(state, buyer.id)
    industry.require(row['used'] < city_revenue.capacity(state, buyer.id)
                     and bill['retail'] <= city_revenue.purchasing_power(state, buyer.id))
    row['used'] += 1
    industry.count(market, 'spent', buyer.id, bill['retail'])
    market['stats']['sent'] += 1


def settle(state, p, order):
    leg, bill = order['cargo'][0], order['private']
    stats = p['market']['stats']
    if order['returning']:
        stats['returned'] += 1
        # No sale. Only completed freight was earned. Release an unexpired
        # reservation to the residents, even if the town changed hands.
        k = order['target']
        if k in p['market']['spent'] and state.turn-order['start'] <= (state.day-1)//10:
            p['market']['spent'][k] -= bill['retail']-leg['paid']
            city_revenue.register(state, k)['used'] -= 1
        return
    if leg['good'] == 'grain':
        from . import grain_market, grain_delivery
        grain_market.transfer(state, order['target'], 'sell', leg['amount'] * grain_delivery.SIZE,
                              load=f"trade:{order['id']}:0", channel='civilian_caravan')
    else:
        absorb(p, order['target'], leg['good'])
    cattle_freight._credit(state, order['seller'], order['source'], order['cash'])
    # The producer may renew one native harvest from realized net receipts.
    # The merchant crew returns from this job; no order can commission mines,
    # manufactured items, extra harvests or a purchase out of public reserves.
    key, good = order['source'], leg['good']
    source, town = state.cities[key], p['towns'][key]
    if (good in industry.materials(8, key) and source.owner != state.player and
            industry.stock(town, good) < 3 and industry.room(p, key, good) > 0):
        cost = (industry.COST[good]*85+99)//100
        if order['cash'] > cost and source.gold >= cost:
            industry.pay(state, source, town, cost, book=False)
            industry.change(town, good, 1)
            industry.count(town, 'produced', good, 1)
            city_revenue.produced(state, key, good)
    stats['arrived'] += 1
    for k, amount in bill.items():
        stats[k] += amount
    # Apportion the funded duty along the actual route. Do not levy the
    # same principal again in the treasury or grant a diplomacy bonus.
    stops = [s['city'] for s in leg['legs'] if state.cities[s['city']].owner != 'neutral']
    for i in range(bill['duty']):
        town = state.cities[stops[i % len(stops)]]
        cattle_freight._credit(state, town.owner, town.id, 1)
    for k in dict.fromkeys(stops):
        city_revenue.register(state, k)['current']['transport'] += 1
    if order['buyer'] != order['seller']:
        city_revenue.delivered(state, order, order['cash'], leg['paid'])


def validate(state, p, valid):
    data = p['market']
    valid(type(data) is dict and set(data) == {'version','pantry','spent','stats'}
          and industry.natural(data['version'], 1, 2) and city_revenue.FIELD in state.extension
          and state.extension.get('fiscal_balance') == 4 and 'grain_delivery' in state.extension)
    for table in ('pantry', 'spent'):
        valid(type(data[table]) is dict and data[table].keys() <= state.cities.keys())
    for stock in data['pantry'].values():
        valid(type(stock) is dict and stock.keys() <= set(DAILY) and all(industry.natural(n) for n in stock.values()))
    valid(all(industry.natural(n) for n in data['spent'].values()))
    s = data['stats']
    valid(type(s) is dict and s.keys() == set(STATS) and all(industry.natural(n) for n in s.values()))
    active = [r for r in p['orders'] if 'private' in r]
    valid(s['sent'] == s['arrived'] + s['returned'] + len(active))
    for r in active:
        leg, bill = r['cargo'][0], r['private']
        valid(len(r['cargo']) == 1 and r['cash'] > 0
              and ((leg['amount'] == 1 and leg['good'] in DAILY) or
                   (data['version'] == 2 and leg['good'] == 'grain' and 4 <= leg['amount'] <= 30))
              and not r['escort'] and type(bill) is dict and set(bill) == set(STATS[4:])
              and all(industry.natural(n) for n in bill.values()) and bill['margin'] > 0
              and bill['retail'] == r['cash']+leg['fee']+sum(bill[k] for k in ('risk','duty','margin','loss')))

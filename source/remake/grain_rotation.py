"""Optional public granary rotation. Lots are physical subsets of existing stocks.

A lot is [original year * 12 + month - 1, variety, units]. City keys survive
conquest. Only production creates new vintages. Debit-only consumers share
the FIFO reconciler, flushed before *every* tagged movement and at commit.
"""
from bisect import bisect_right
from math import expm1, log1p

from .errors import GameError

CUTS = (12, 24, 36, 60, 84)
BPS = ((20, 50, 100, 200, 600, 1500), (50, 150, 400, 1000, 2500, 5000))
POLICIES = ('auto', 'reserve', 'sell', 'manual')
SCALE = 1_000_000
# Annual probability to monthly hazard, before climate/exposure modifiers.
MONTHLY = tuple(tuple(round(-expm1(log1p(-r / 10000) / 12) * SCALE)
                      for r in rates) for rates in BPS)


def month(state):
    return state.year * 12 + state.month - 1


def ledger(state):
    return getattr(state, 'extension', {}).get('public_granary', {}).get('rotation')


def total(lots):
    return sum(r[2] for r in lots)


def add(lots, items):
    for date, kind, qty in items:
        if not qty:
            continue
        pos = bisect_right(lots, [date, kind])
        if pos < len(lots) and lots[pos][:2] == [date, kind]:
            lots[pos][2] += qty
        else:
            lots.insert(pos, [date, kind, qty])


def extract(lots, qty, *, purpose='fifo', now=0):
    if not qty:
        return []
    order = lots
    if purpose == 'expedition':
        # Compare the next year's storage risk, breaking ties with newer grain.
        def risk(r):
            return (sum(MONTHLY[r[1] % 2][bisect_right(CUTS, now-r[0]+n)]
                        for n in range(12)) * (125 if r[1] >= 2 else 100), -r[0])
        order = sorted(lots, key=risk)
    elif purpose in ('pay', 'harvest'):
        cutoff = 24 if purpose == 'pay' else 12
        order = [r for r in lots if now-r[0] < cutoff]
    result = []
    for r in order:
        units = min(qty, r[2])
        result.append([r[0], r[1], units])
        r[2] -= units
        qty -= units
        if not qty:
            break
    if qty:
        # Commands are transactional. Fail closed on impossible cargo or quality.
        raise ValueError('Insufficient grain of selected quality')
    lots[:] = [r for r in lots if r[2]]
    return result


def variety(game, key):
    lon, lat = game.catalog.data['city_coordinates'][key]
    return int(lat < 33 and lon >= 98)


def _site(game, key):
    return dict(kind=variety(game, key), lots=[], market=[], policy='auto',
                fraction=0, lost=0, exposed=0, bought=0, sold=0)


def configure(game, state, flag):
    pool = state.extension.get('public_granary', {})
    if flag is not True or pool.get('version') != 2 or 'grain_market' not in state.extension:
        raise GameError('糧齡輪換需要實體官倉、倉防與地方糧市。')
    now = month(state)
    cities = {}
    for key, city in state.cities.items():
        row = cities[key] = _site(game, key)
        add(row['lots'], [(now, row['kind'], city.grain)])
        add(row['market'], [(now, row['kind']+2, state.extension['grain_market'][key]['stock'])])
    pool['rotation'] = dict(version=1, period=now, traded=now, cities=cities, loads={})
    # Historical openings can include a disaster receipt before the first decision.
    for key, n in inventory(state).items():
        if not key.startswith('salvage:'):
            raise ValueError('Unidentified opening grain '+key)
        pack(state, key, [(now, cities[key.split(':',2)[2]]['kind'], n)])


def split(game, state, parent, key, qty):
    if ledger(state):
        row = ledger(state)['cities'][key] = _site(game, key)
        row['lots'] = take(state, parent, qty)


def policy(state, key):
    data = ledger(state)
    return data['cities'][key]['policy'] if data else 'auto'


def choose(game, state, payload):
    if (not ledger(state) or set(payload) != {'city', 'policy'}
            or payload['policy'] not in POLICIES):
        raise GameError('官倉輪換策略無效。')
    city = game._owned_city(state, payload['city'])
    ledger(state)['cities'][city.id]['policy'] = payload['policy']


def sync(state, city):
    lots = ledger(state)['cities'][city.id]['lots']
    diff = total(lots) - city.grain
    if diff < 0:
        raise ValueError(f'Untracked grain receipt {city.id} {-diff}')
    if diff:
        extract(lots, diff)
    return lots


def reconcile(state):
    if ledger(state):
        for city in state.cities.values():
            sync(state, city)
        loads = ledger(state)['loads']
        sizes = inventory(state)
        for key in list(loads):
            if key not in sizes:
                del loads[key]
            else:
                unpack(state, key, 0, remaining=sizes[key])


def crop(state, city, qty):
    if qty and ledger(state):
        row = ledger(state)['cities'][city.id]
        add(sync(state, city), [(month(state), row['kind'], qty)])


def take(state, city, qty, purpose='fifo'):
    if not qty or not ledger(state):
        return []
    return extract(sync(state, city), qty, purpose=purpose, now=month(state))


def deposit(state, city, items):
    if items:
        add(sync(state, city), items)


def move(state, city, target, qty):
    if city is not target:
        deposit(state, target, take(state, city, qty))


def pack(state, key, items):
    if items:
        add(ledger(state)['loads'].setdefault(key, []), items)


def load(state, key, city, qty, purpose='fifo'):
    pack(state, key, take(state, city, qty, purpose))


def unpack(state, key, qty, *, remaining=None, close=False):
    if not ledger(state):
        return []
    loads = ledger(state)['loads']
    lots = loads.get(key, [])
    if remaining is not None and total(lots) > remaining:
        extract(lots, total(lots)-remaining)
    items = extract(lots, qty)
    if close or not lots:
        loads.pop(key, None)
    return items


def unload(state, key, city, qty, **kw):
    deposit(state, city, unpack(state, key, qty, **kw))


def payable(state, city):
    if not ledger(state):
        return city.grain
    now = month(state)
    return sum(q for d, k, q in sync(state, city) if now-d < 24)


def restock(state, key, receipt):
    if ledger(state):
        row = ledger(state)['cities'][key]
        extract(row['market'], receipt['overflow'])
        add(row['market'], [(month(state), row['kind']+2, receipt['restocked'])])


def exchange(state, key, direction, qty, channel):
    if not ledger(state):
        return
    lots = ledger(state)['cities'][key]['market']
    city = state.cities[key]
    if direction == 'sell':
        add(lots, take(state, city, qty))
    else:
        items = extract(lots, qty, now=month(state),
                        purpose={'rotation':'harvest', 'payroll':'pay'}.get(channel, 'fifo'))
        if channel not in ('processing', 'household', 'grain_relief', 'battle'):
            deposit(state, city, items)
        return items


def discount(state, city, rate):
    """Posted price for the next FIFO lot. Do not mutate state on inquiry."""
    if ledger(state):
        lots = ledger(state)['cities'][city.id]['lots']
        skip = total(lots)-city.grain
        for d, _, q in lots:
            if skip < q:
                pct = (100, 100, 95, 85, 70, 50)[bisect_right(CUTS, month(state)-d)]
                return max(1, rate*pct//100)
            skip -= q
    return rate


def exposure(game, state, key, capacity, stock, at, weather):
    from . import granary_safety
    site = granary_safety.site(state, key)
    lon, lat = game.catalog.data['city_coordinates'][key]
    season = at % 12 + 1
    humidity = 15 if lat < 33 and lon >= 98 else -10 if lon < 105 else 0
    heat = (20 if 5 <= season <= 9 else -15 if season in (11, 12, 1, 2) else 0)
    crowd = min(50, max(0, stock*100//max(1, capacity) - 85))
    damage = 100-site.get('durability', 100)
    guard = 6*state.extension['public_granary']['levels'].get(key, 0) + 8*site.get('fort', 0)
    hazard = sum(weather.get(k, 0)*w for k,w in (('typhoon', 6), ('flood', 10), ('locust', 4)))
    return max(35, 100+humidity+heat+crowd+damage+hazard-guard)


def decay(lots, start, factor, carry):
    # Carry sub-unit losses across lots and months, including tiny stores.
    loss = 0
    for lot in lots:
        d, kind, q = lot
        ppm = MONTHLY[kind % 2][bisect_right(CUTS, start-d)]
        ppm = min(SCALE, ppm*factor*(125 if kind >= 2 else 100)//10000)
        n, carry = divmod(q*ppm + carry, SCALE)
        lot[2] -= n
        loss += n
    if loss:
        lots[:] = [r for r in lots if r[2]]
    return loss, carry


def age(game, state):
    """Age closing stocks once, before crediting the next month's crops."""
    from . import public_granary, regional_hazards, strategic_granary
    data = ledger(state)
    if not data or data['period'] == month(state):
        return
    seats = public_granary.headquarters(game, state)
    hits = regional_hazards.current(state)
    for key, city in state.cities.items():
        row = data['cities'][key]
        cap = public_granary.capacity(game, state, city, seats)
        factor = exposure(game, state, key, cap, city.grain, data['period'], hits.get(key, {}))
        loss, carry = decay(sync(state, city), data['period'], factor, row['fraction'])
        row.update(exposed=city.grain, lost=loss, fraction=carry, bought=0, sold=0)
        if loss and strategic_granary.enabled(state):
            strategic_granary.spending(state, city, loss, 'warehouse')
        city.grain -= loss
    data['period'] = month(state)


def census(state):
    rows = ledger(state)['cities'].values()
    now = month(state)
    result = {field: sum(r[field] for r in rows)
              for field in ('lost', 'exposed', 'sold', 'bought')}
    for cutoff in (0, 36, 60):
        result[str(cutoff)] = sum(q for r in rows for d, _, q in r['lots'] if now-d >= cutoff)
    return result


def validate(state, game=None):
    data = ledger(state)
    now = month(state)
    if (type(data) is not dict or set(data) != {'version','period','traded','cities','loads'}
            or any(type(data[k]) is not int for k in ('version','period','traded'))
            or data['version'] != 1 or data['period'] != now or data['traded'] != now
            or type(data['cities']) is not dict or data['cities'].keys() != state.cities.keys()
            or type(data['loads']) is not dict):
        raise ValueError('Rotation periods')

    def check(lots):
        if not isinstance(lots, list):
            raise ValueError('Grain lots')
        prev = (0, -1)
        amount = 0
        for lot in lots:
            if (type(lot) is not list or len(lot) != 3 or any(type(n) is not int for n in lot)
                    or not 0 < lot[0] <= now or not 0 <= lot[1] <= 3 or not 0 < lot[2] <= 100_000_000
                    or (lot[0],lot[1]) <= prev):
                raise ValueError('Invalid grain lot')
            prev = lot[0], lot[1]
            amount += lot[2]
        return amount

    nums = ('kind','fraction','lost','exposed','bought','sold')
    fields = {*nums,'lots','market','policy'}
    for key, r in data['cities'].items():
        if (type(r) is not dict or r.keys() != fields or r['policy'] not in POLICIES
                or any(type(r[n]) is not int or not 0 <= r[n] <= 100_000_000 for n in nums)
                or r['kind'] > 1 or r['fraction'] >= SCALE or r['lost'] > r['exposed']
                or game is not None and r['kind'] != variety(game,key)
                or check(r['lots']) != state.cities[key].grain
                or check(r['market']) != state.extension['grain_market'][key]['stock']):
            raise ValueError(f'Grain ledger imbalance {key}')
    cargo = {key: check(lots) for key,lots in data['loads'].items()}
    sizes = inventory(state)
    if cargo != sizes:
        key = next(k for k in cargo.keys() | sizes.keys() if cargo.get(k) != sizes.get(k))
        raise ValueError(f'Invalid grain consignment {key} {cargo.get(key)} vs {sizes.get(key)}')


def advice(state, city, monthly, front, available=None):
    from . import fiscal, strategic_granary
    row = ledger(state)['cities'][city.id]
    if available is None:
        available = strategic_granary.available(state, city)
    stock = available - fiscal.commitments(state, city)[1]
    months = {'auto':12, 'reserve':24, 'manual':12, 'sell':6}[row['policy']]
    if front:
        months = max(36, months)
    free = max(0, stock - 500 - months*monthly)
    aged = sum(q for d, _, q in row['lots'] if month(state)-d >= 36)
    return min(free, max(aged, monthly if row['policy']=='sell' else 0)), free


def monthly_need(game, state, key, troops):
    from . import city_economy
    pop = state.extension['city_development']['cities'][key]['population']
    town = city_economy.town_level(game, state, key)
    return city_economy.civilian_grain(pop, town, state=state) + troops.get(key, 0)


def stabilize(game, state):
    """One post-relief local market pass, with live stocks and committed funds."""
    from . import (city_economy, facilities, fiscal, grain_market, operations, payroll,
                   public_granary, regional_hazards, strategic_granary, winter_supply)
    data = ledger(state)
    if not data or data['traded'] == month(state):
        return
    data['traded'] = month(state)
    batch = facilities._rule(game, 'trade_batch_grain')
    attacks = winter_supply.threatened(state)
    seats = public_granary.headquarters(game, state)
    troops = city_economy.garrison_grain(game, state)
    hits = regional_hazards.current(state)
    with strategic_granary.quote_commitments(state):
        for key, city in state.cities.items():
            row = data['cities'][key]
            mode = row['policy']
            if city.owner == 'neutral' or mode == 'manual' or key in attacks or hits.get(key):
                continue
            market = grain_market.row(state, key)
            if not market:
                continue
            if not operations.allowed(state, city, 'grain'):
                continue
            town = city_economy.town_level(game, state, key)
            due = payroll.monthly_due(state, city)
            monthly = monthly_need(game, state, key, troops) + due['grain']
            account = state.extension.get('taxation', {}).get('cities', {}).get(key, {})
            meal = state.extension['food']['cities'][key]['meal']
            if meal.get('missing') or account.get('hungry') or account.get('debt'):
                continue
            sync(state, city)
            aged, free = advice(state, city, monthly, False)
            lean = state.month in (3, 4, 5, 6) and market['stock'] < market['monthly_supply']*2
            if aged or lean or mode == 'sell':
                rate = facilities.market_rate(game,town,'sell',state.month,state=state,city=key)
                base = facilities.market_base(game,town,'sell',state)
                if not aged and not lean and rate < base:
                    continue
                rate = discount(state, city, min(base, rate) if lean else rate)
                qty = min(free, grain_market.available(state,key,'sell'), 3*batch,
                          max(aged, monthly if lean or mode == 'sell' else 0))
                income = qty*rate//batch
                if income and city.gold+income <= 100_000_000:
                    grain_market.transfer(state,key,'sell',qty,gold=income,rate=rate,channel='rotation')
                    city.grain -= qty
                    city.gold += income
                    row['sold'] = qty
            elif state.month in (8, 9, 10, 11) and city.grain < monthly*(24 if mode == 'reserve' else 12):
                rate = facilities.market_rate(game,town,'buy',state.month,state=state,city=key)
                if rate > facilities.market_base(game,town,'buy',state):
                    continue
                cash = max(0, city.gold - fiscal.commitments(state,city)[0] - 6*due['gold'] - 500)
                if state.extension.get('civic_affairs', {}).get('version') == 4 and city.owner != state.player:
                    from . import local_finance
                    cash = local_finance.purchase_budget(state, city, account, due['gold'], cash)
                fresh = sum(q for d, _, q in row['market'] if month(state)-d < 12)
                qty = min(public_granary.room(game,state,city,seats), fresh, cash*batch//rate,
                          market['stock']-market['monthly_supply'], 2*batch)
                if qty > 0:
                    cost = (qty*rate+batch-1)//batch
                    grain_market.transfer(state,key,'buy',qty,gold=cost,rate=rate,channel='rotation')
                    city.gold -= cost
                    city.grain += qty
                    row['bought'] = qty


def unit_id(unit):
    return ('convoy:' if 'cargo' in unit else 'march:') + str(unit['id'])


def handoff(state, sender, receiver, amount):
    remaining = sender['cargo']['grain'] + sender['journeys'][-1]['supply']['remaining']
    pack(state, unit_id(receiver), unpack(state, unit_id(sender), amount, remaining=remaining))


def fleet_id(council, fleet):
    return 'fleet:' + next(k for k, f in council['fleets'].items() if f is fleet)


def support_id(row):
    return 'support:'+str(row['officers'][0])


def enlist(state, columns, qty):
    """Move already paid baggage into the battle, before it can auto-resolve."""
    if not ledger(state):
        return
    items = []
    for column in columns:
        n = column['supply']['remaining']
        add(items, unpack(state, unit_id(column), n, remaining=n, close=True))
    # Fractional meal credits may carry over into one whole ration.
    if qty > total(items):
        d, k = items[0][:2] if items else (month(state), ledger(state)['cities'][columns[0]['source']]['kind'])
        add(items, [(d,k,qty-total(items))])
    pack(state, 'battle:attackers', items)


def field_return(state, side, qty):
    if ledger(state):
        pack(state, 'march:'+str(state.extension['travel']['counter']),
             unpack(state,'battle:'+side,qty))


def warehouse(state, row, site, amount):
    # Outstanding and captured consignments stay at the physical quay.
    if ledger(state) and amount:
        live = sum(row['balances'][k] for k in ('cargo','bank0','bank1','rations'))
        pack(state, 'warehouse:'+site,
             unpack(state, 'chain:'+str(row['id']), amount, remaining=live))


def inventory(state):
    """Join transit lots to live carriers. Rebuild after a movement or change of custody."""
    ext = state.extension
    council = ext.get('strategy_council', {})
    industry = council.get('industry', {})
    sizes = {}
    for m in ext.get('travel', {}).get('marches', ()):
        sizes[unit_id(m)] = m['supply']['remaining']
    for c in ext.get('logistics', {}).get('convoys', ()):
        sizes[unit_id(c)] = c['cargo']['grain'] + c['journeys'][-1]['supply']['remaining']
    for order in industry.get('orders', ()):
        for i, item in enumerate(order['cargo']):
            if item['good'] == 'grain':
                sizes[f"trade:{order['id']}:{i}"] = 100*item['amount']
    for name, qty in industry.get('unclaimed', {}).items():
        if name.endswith('|grain'):
            sizes['claim:'+name] = qty*100
    for key, mine in industry.get('mining', {}).items():
        if 'rations' in mine:
            sizes['mine:'+key] = mine['rations']
    for key, post in council.get('road_posts', {}).items():
        sizes['post:'+key] = post['grain']
    for key, fleet in council.get('fleets', {}).items():
        if 'cargo' in fleet:
            sizes['fleet:'+key] = fleet['cargo']+fleet['provisions']
    for key, qty in ext.get('operational_rules', {}).get('quay', {}).items():
        sizes['quay:'+key] = qty
    for key, node in ext.get('transport_infrastructure', {}).get('nodes', {}).items():
        sizes['warehouse:'+key] = node['seized'] + node['unclaimed']
    for key, job in ext.get('transport_infrastructure', {}).get('jobs', {}).items():
        sizes['chain:'+key] = sum(job['balances'][k] for k in ('cargo','bank0','bank1','rations'))
    for section in ('envoys','envoy_refunds'):
        for key, row in ext.get('diplomacy', {}).get(section, {}).items():
            if row['resource'] == 'grain':
                sizes['envoy:'+key] = row['amount']
    for key, row in ext['public_granary']['safety'].items():
        last = row['last']
        if last.get('turn') == state.turn:
            sizes['salvage:'+str(state.turn)+':'+key] = last['loss']['grain']-last['rescued']
    battle = (state.battle or {}).get('extended', {})
    supply = battle.get('supply', {})
    if supply.get('settlement') is None:
        for side, row in supply.get('sides', {}).items():
            sizes['battle:'+side] = row['remaining']
        for row in battle.get('reinforcements', {}).get('pending', ()):
            sizes[support_id(row)] = row.get('rations', {}).get('remaining', row['grain'])
    for row in ext.get('battle_reinforcement_returns', ()):
        sizes[support_id(row)] = row['grain']
    return {k:v for k,v in sizes.items() if v}


def outlook(game, state, city, capacity, troops, front, available):
    """Read-only. Forecast today's batches with no receipts, withdrawals or future shocks."""
    from . import granary_safety, operations, payroll
    key = city.id
    row = ledger(state)['cities'][key]
    now = month(state)
    lots = [lot[:] for lot in row['lots']]
    bands = [0]*6
    weight = 0
    rice = 0
    for date, kind, qty in lots:
        bands[bisect_right(CUTS, now-date)] += qty
        weight += qty*(now-date)
        rice += (kind % 2)*qty
    oldest = lots[0][0] if lots else None
    projected = city.grain
    fraction = row['fraction']
    for start in range(now, now+12):
        factor = exposure(game, state, key, capacity, projected, start, {})
        n, fraction = decay(lots, start, factor, fraction)
        projected -= n
    needs = monthly_need(game, state, key, troops)
    sell, send = advice(state, city, needs + payroll.monthly_due(state, city)['grain'], front, available)
    site = granary_safety.site(state, key)
    level = state.extension['public_granary']['levels'].get(key, 0)
    residual = (100-10*level)*(100-15*site.get('fort',0))
    fire = residual*(100+(100-site.get('durability',100))//2)//10000
    return dict(policy=row['policy'], bands=bands, rice=rice, capacity=capacity,
                age=round(weight/max(1,city.grain),1), oldest=[oldest//12, oldest%12+1] if oldest is not None else None,
                projected=city.grain-projected, monthly=needs, loss=row['lost'], sold=row['sold'], bought=row['bought'],
                sell=sell, transfer=max(0,send-sell), automatic=operations.allowed(state, city, 'grain'),
                humidity=exposure(game,state,key,capacity,city.grain,now,{}), fire=fire,
                durability=site.get('durability',100), fort=site.get('fort',0))

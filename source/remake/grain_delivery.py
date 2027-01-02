"""Optional 20/21. A read batch is valid only until the next physical order."""
from collections import Counter, defaultdict

from . import agriculture, fiscal, public_granary, strategic_granary
from .errors import GameError

FIELD = 'grain_delivery'
SIZE = 100


def compatible(state, value):
    return (type(value) is int and value in (1, 2)
            and state.extension.get(fiscal.FIELD) == 4
            and public_granary.enabled(state)
            and strategic_granary.enabled(state, 'coordination'))


def configure(state, value):
    if not compatible(state, value):
        raise GameError('糧運試行需要⑲、官倉及戰略儲備協調。')
    state.extension[FIELD] = value


def cargo(state, pool):
    """Onward goods only. Buyer and seller swap legs can have opposite destinations."""
    for order in pool['orders']:
        if order['returning'] or 'private' in order:
            continue
        for i, leg in enumerate(order['cargo']):
            key = leg['to']
            if leg['good'] == 'grain' and state.cities[key].owner == order['seller' if i else 'buyer']:
                yield key, SIZE * leg['amount'], order


def escorts(state):
    for f in state.extension.get('strategy_council', {}).get('fleets', {}).values():
        if (f.get('cargo') and f['mission']=='escort' and
                f['owner']==state.cities[f['base']].owner==state.cities[f['target']].owner):
            yield f['target'], f['cargo'], f['remaining']


def snapshot(game, state, pool):
    """Index incoming consignments, troops' commitments and seats once per read.

    Discard on dispatch, arrival, recall, capture, reserve/stock, route, fleet,
    roster, calendar or warehouse changes. No index is stored in a save.
    """
    memo = agriculture.batch_cache(game, state)
    if FIELD in memo:
        return memo[FIELD]
    incoming, held, waiting = Counter(), Counter(), Counter()
    for key, amount, order in cargo(state, pool):
        incoming[key] += amount
        if order['reason']:
            held[key] += amount
    for team in state.extension.get('logistics', {}).get('convoys', ()):
        key = team['target']
        if (team['status'] != 'returning' and not team['delivery_done'] and not team['target_march']
                and key in state.cities and team['owner'] == state.cities[key].owner):
            incoming[key] += team['cargo']['grain']
    for key, amount, eta in escorts(state):
        incoming[key] += amount
        if not eta:
            held[key] += amount
    waiting.update(state.extension.get('operational_rules', {}).get('quay', {}))
    for name, count in pool['unclaimed'].items():
        owner, key, kind = name.split('|')
        if kind == 'grain' and state.cities[key].owner == owner:
            waiting[key] += count * SIZE
    seats = public_granary.headquarters(game, state)
    rows = {}
    books = {}

    def at(city):
        from . import faction_economy
        key = city.id
        if key not in rows:
            if city.owner not in books:
                books[city.owner] = faction_economy.pending(state, city.owner, granary=True)
            r = strategic_granary.protection(state, city, book=books[city.owner])
            limit = public_granary.capacity(game, state, city, seats)
            # Construction rations have already left the warehouse in 19.
            # Maintain the ordinary 1,500 stock floor without charging it twice.
            r.update(capacity=limit, incoming=incoming[key], held=held[key], waiting=waiting[key],
                     room=max(0, limit-city.grain-incoming[key]-waiting[key]),
                     lots=max(0, min(r['free'], city.grain-1500))//SIZE)
            rows[key] = r
        return rows[key]

    memo[FIELD] = at
    return at


def remaining_turns(game, state, cargo, buyer, seller, assemble):
    """Use the movement clock for both quotes and the shortage forecast."""
    from . import merchandise
    return max(1, max((leg['days'] - leg.get('elapsed', 0) + 9)//10 + int(
        assemble and not leg.get('elapsed') and len(leg['legs']) > 1 and
        not merchandise.patrolled(game, state, seller if i else buyer, leg['legs'][0]['route']))
        for i, leg in enumerate(cargo)))


def forecast(game, state, owner, shipments, *, single_owner=False):
    """Only project reachable, non-delayed orders. In swaps both legs must arrive."""
    from . import industry
    memo = agriculture.batch_cache(game, state)
    # A report shares one arrival board. A single AI decision discards
    # its board on every action, so price only its own incoming legs.
    dates = 'delivery_dates'
    if single_owner and dates not in memo:
        dates = (dates, owner)
    if dates not in memo:
        arrivals = defaultdict(list)
        for key, amount, order in cargo(state, industry.pool(state)):
            if single_owner and state.cities[key].owner != owner:
                continue
            if (order['reason'] or state.cities[order['source']].owner != order['seller']
                    or state.cities[order['target']].owner != order['buyer']):
                continue
            eta = remaining_turns(game, state, order['cargo'], order['buyer'], order['seller'],
                                  not order['escort'] and state.turn == order['start'])
            arrivals[state.cities[key].owner].append((key, eta, amount))
        for key, amount, eta in escorts(state):
            if eta:
                arrivals[state.cities[key].owner].append((key, eta, amount))
        memo[dates] = arrivals
    for key, eta, amount in memo[dates].get(owner, ()):
        shipments[key][eta] += amount


def trade_options(game, state, pool, buyer, seller, batches, holds, batch):
    """One cash bid per lot count, same landed-cost ordering as the cargo desk."""
    from . import merchandise
    cache = agriculture.batch_cache(game, state).setdefault('grain_bids', {})
    key = buyer.id, seller.id, batches
    if key in cache:
        return cache[key]
    options = merchandise.quotes(game, state, pool, buyer, seller, 'grain', batches,
                                 holds, barter=False, batch=batch)
    cache[key] = min(options, key=lambda bid: (bid['fee'], bid['turns'], bid['days']), default=None)
    return cache[key]


def terms(bid):
    return dict(fee=bid['fee'], days=bid['days'], turns=bid['turns'],
                route=[step['route'] for step in bid['cargo'][0]['legs']])


def counter(game, state, pool, local, foreign, direction, stock, room, holds, batch):
    """Preserve foreign cash and food floors in addition to the export policy."""
    buy = direction == 'buy'
    buyer, seller = (local, foreign) if buy else (foreign, local)
    budget = buyer.gold - (0 if buy else 500)
    maximum = min(3, (stock if buy else room)//SIZE)
    if budget <= 0 or not maximum:
        return None
    options = []
    for lots in range(1, maximum+1):
        bid = trade_options(game, state, pool, buyer, seller, lots, holds, batch)
        if not bid or bid['cash'] + bid['fee'] > budget:
            break
        options.append(terms(bid))
        rate = bid['unit']
    if options:
        return dict(city=local.id, partner_city=foreign.id, direction=direction, resource='grain',
                    size=SIZE, rate=rate, maximum=len(options), shipping=options)


def contract(game, state, city, target, order):
    from . import friendly_trade, industry, merchandise
    count = order['batches']
    foreign = state.cities[order['partner_city']]
    buyer, seller = (city, foreign) if order['direction']=='buy' else (foreign, city)
    pool = industry.pool(state)
    # One read pass including authorization and exact price/route revalidation.
    with agriculture.reading_duty(game, state):
        rows = friendly_trade.offers(game, state, city.owner, [city.id], [target]).get(target, ())
        row = next((v for v in rows if v.get('shipping') and v['direction']==order['direction']
                    and v['partner_city']==foreign.id and v['rate']==order['rate']), None)
        if not row or count > row['maximum'] or order['shipping'] != row['shipping'][count-1]:
            raise GameError('糧運條件已變，請重新查價。')
        holds, batch = trade_batch(game, state, pool)
        bid = trade_options(game, state, pool, buyer, seller, count, holds, batch)
    merchandise.dispatch(state, pool, bid, diplomatic_batch=batch)
    game._note(state, f"糧運 #{pool['next']-1} · {count*SIZE} · {bid['turns']} 旬")


def trade_batch(game, state, pool):
    from . import industry, workforce
    memo = agriculture.batch_cache(game, state)
    if 'grain_counters' not in memo:
        memo['grain_counters'] = industry.incoming(pool), workforce.index(state, pool)
    return memo['grain_counters']

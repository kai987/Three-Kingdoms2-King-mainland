"""Standing market instructions. A term is one calendar month, including the initial shipment."""
from . import agriculture, command_books, industry, merchandise, workforce
from .industry import natural, require

TERMS = (3, 6, 12)
LIMIT = 12
REASONS = ('', 'ownership', 'books', 'market', 'price', 'funds')


def check(p, months, bid, aid):
    require(natural(months) and months in TERMS and not (aid or bid['payment']))
    require(sum(c['left'] > 0 for c in p.get('contracts', ())) < LIMIT)


def register(state, p, bid, months, sale, escort):
    # The first real order supplies the unique ID and signed price.
    records = p.setdefault('contracts', [])
    records[:] = [c for c in records if c['left'] or state.turn - c['next'] < 9]
    while len(records) >= 2 * LIMIT:
        records.remove(next(c for c in records if not c['left']))
    record = {k:bid[k] for k in ('buyer','seller','source','target','good','amount','cash','fee')}
    record.update(id=p['next'] - 1, sale=sale, escort=escort, months=months,
                  left=months - 1, missed=0, start=state.turn, reason='', next=state.turn + 3)
    records.append(record)


def principal(c):
    return c['seller' if c['sale'] else 'buyer']


def cancel(p, owner, identity):
    require(natural(identity, 1))
    record = next((c for c in p.get('contracts', ()) if c['id'] == identity), None)
    require(record and record['left'] and principal(record) == owner)
    p['contracts'].remove(record)  # Actual shipments, payments and command receipts stand.


def advance(game, state):
    p = industry.pool(state)
    if not p or not p.get('contracts'):
        return
    holds = batch = None
    with agriculture.reading_duty(game, state):
        for c in p['contracts']:
            if not c['left']:
                continue
            seller, buyer = (state.cities[c[k]] for k in ('source','target'))
            owner, sale = principal(c), c['sale']
            if seller.owner != c['seller'] or buyer.owner != c['buyer']:
                c.update(reason='ownership', left=0)
                continue
            if c['next'] > state.turn:
                continue
            c['left'] -= 1
            c['next'] += 3
            c['missed'] += 1
            if not command_books.can_spend(state, owner, 'strategy'):
                c['reason'] = 'books'
                continue
            if holds is None:
                holds, batch = industry.incoming(p), workforce.index(state, p)
            if sale:
                bids = list(merchandise.buyers(game, state, p, seller, c['good'], c['amount'],
                                               holds, buyer.id, batch=batch))
            else:
                bids = merchandise.quotes(game, state, p, buyer, seller, c['good'], c['amount'],
                                           holds, barter=False, batch=batch)
            if not bids:
                c['reason'] = 'market'
                continue
            bid = min(bids, key=lambda b:(b['cash'] + b['fee'], b['days']))
            total = bid['cash'] + bid['fee']
            if (bid['cash'] < c['cash'] if sale else total > c['cash'] + c['fee']):
                c['reason'] = 'price'
                continue
            if buyer.gold < total + 5 * c['escort']:
                c['reason'] = 'funds'
                continue
            merchandise.dispatch(state, p, bid, escort=c['escort'], sale=sale, contract_batch=batch)
            # Stock, reservations, export quota and available labour all changed.
            holds = batch = None
            c['missed'] -= 1
            c['reason'] = ''


def validate(game, state, p, valid):
    entries = p.get('contracts', [])
    valid(type(entries) is list and len(entries) <= LIMIT * 2)
    ids = set()
    for c in entries:
        valid(type(c) is dict and set(c) == set('id sale escort months left missed start next reason buyer seller source target good amount cash fee'.split()))
        valid(natural(c['id'], 1, p['next'] - 1) and c['id'] not in ids)
        ids.add(c['id'])
        valid(type(c['sale']) is bool and type(c['escort']) is bool and
              (not c['escort'] or p['stage'] >= 7 and not c['sale']))
        valid(all(type(c[k]) is str and c[k] in game.catalog.factions and c[k]!='neutral' for k in ('buyer','seller')))
        valid(all(type(c[k]) is str and c[k] in state.cities for k in ('source','target')))
        valid(c['source'] != c['target'] and (not c['sale'] or c['seller'] != c['buyer']) and
              type(c['good']) is str and c['good'] in industry.goods(p) and natural(c['amount'],1,3))
        valid(natural(c['cash']) and natural(c['fee']) and c['reason'] in REASONS)
        valid(natural(c['months']) and c['months'] in TERMS and natural(c['left'],0,c['months']-1) and
              natural(c['missed'],0,c['months']-c['left']-1) and natural(c['start'],1,state.turn) and
              natural(c['next']) and (not c['left'] or c['next'] > state.turn))
        if c['reason'] != 'ownership':
            valid(c['next'] == c['start'] + (c['months']-c['left'])*3 and c['next'] <= state.turn + 3)
        else:
            valid(not c['left'])
    valid(sum(c['left']>0 for c in entries) <= LIMIT)

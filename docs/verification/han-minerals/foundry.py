"""Isolate two workings and one workshop on the October 208 network."""
from copy import deepcopy
from test_remake_mining import launch
from remake import command_books, industry, merchandise, strategy, workforce

game = launch('208-10', 'wei').game
state = game.state
council = state.extension[strategy.KEY]
p = industry.pool(state)
a, b = state.cities['zhao'], state.cities['wei']
src, dst = p['towns'][a.id], p['towns'][b.id]
assert not src['stock'] and not dst['stock'] and not dst['level']
sites = ('wuan', 'handan')
opening = (a.gold + b.gold, a.grain + b.grain)


def order(city, op, **payload):
    industry.order(game, state, city, council, dict(city=city.id, action='industry', op=op, **payload))


def ledger(tag):
    roles = workforce.index(state, p)
    people = {}
    for city in (a, b):
        r = workforce.allocate(state, p, city.id, roles)
        assert r['free'] + r['other'] + sum(r['jobs'].values()) == r['population']
        people[city.id] = {k:v for k,v in r['jobs'].items() if v}
    expected = {
        'open': ({'builders':900}, {}),
        'coal-ready': ({'builders':600}, {}),
        'both-ready': ({'miners':240}, {}),
        'in-transit': ({'carriers':30}, {}),
        'smelting': ({}, {'smelters':100}),
    }
    assert (people[a.id], people[b.id]) == expected.get(tag, ({}, {})), (tag, people)
    paid = (opening[0]-a.gold-b.gold, opening[1]-a.grain-b.grain)
    print(tag, state.turn, 'net gold/grain', paid, 'jobs', people,
          'stock', src['stock'], dst['stock'], flush=True)
    return paid


def step():
    # Hold other subsystems fixed. Run the same settlement twice at each date.
    strategy.settle(game, state)
    snapshot = deepcopy((p, a.gold, a.grain, b.gold, b.grain))
    strategy.settle(game, state)
    assert snapshot == (p, a.gold, a.grain, b.gold, b.grain)
    state.turn += 1
    if state.day == 21:
        state.day = 1
        state.year += state.month == 12
        state.month = state.month % 12 + 1
    else:
        state.day += 10
    command_books.initialize(game, state)


for key in sites:
    order(a, 'develop_site', site=key)
order(b, 'upgrade')
order(b, 'appoint', actor=b.roster.officer_ids[0])
assert ledger('open') == (870, 0)
for i in range(12):
    step()
    if i == 5:
        assert not src['stock']
        order(a, 'pause_site', site='wuan')
        ledger('coal-ready')
assert not src['stock']
order(a, 'resume_site', site='wuan')
assert ledger('both-ready') == (870, 450)
for i in range(3):
    step()
assert src['stock'] == {'coal':1, 'iron_ore':1}
for key in sites:
    order(a, 'pause_site', site=key)
assert ledger('extracted') == (877, 470)
freight = 0
for good in ('coal', 'iron_ore'):
    choices = merchandise.inquiry(game, state, b.id, good, 1)
    bid = min((v for v in choices if v['source'] == a.id), key=lambda v:(v['fee'],v['days']))
    print('order', good, 'days', bid['days'], 'fee', bid['fee'])
    assert (bid['days'], bid['fee']) == (8, 2), good
    order(b, 'buy', bid=bid, escort=False, aid='')
    freight += bid['fee']
assert not dst['stock']
ledger('in-transit')
for i in range(18):
    step()
    if not p['orders']:
        break
assert not p['orders'] and dst['stock'] == {'coal':1, 'iron_ore':1}
ledger('received')
order(b, 'craft', good='iron', fuel='coal')
ledger('smelting')
step()
assert dst['consumed'] == {'coal':1, 'iron_ore':1}
assert dst['stock'] == {'iron':1}
assert ledger('finished') == (878+freight, 470)

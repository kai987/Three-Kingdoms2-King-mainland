"""Opt-in warehouse and friendly delivery rules, actual 234-02 command paths."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import (agriculture, command_books, diplomacy, dynamic_diplomacy, food_trade, friendly_trade,
                    grain_delivery, grain_flow, grain_units, industry, merchandise, public_granary,
                    strategic_granary, strategy, workforce)
from remake.errors import GameError
from remake.session import CampaignSession


class Delivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        config = json.loads((ROOT/'docs/verification/tax-long/plan.json').read_text())
        rules = json.loads((ROOT/config['rules']).read_text()) | config['options']
        cls.opts = dict(rules, taxation=5, fiscal_balance=4, seed=18402, faction='shu')
        cls.session = CampaignSession([ROOT/'game/data/campaigns/234-02.json'], record_journal=False)
        cls.session.command('new', dict(cls.opts, grain_delivery=2), 0)
        cls.opening = cls.session.export_save(compact=True)

    def setUp(self):
        self.session.load_save(self.opening, self.session.revision)
        self.refresh()

    def refresh(self):
        self.g = self.session.game
        self.s = self.g.state
        self.p = industry.pool(self.s)
        self.a, self.b = (self.s.cities[k] for k in ('shujun', 'guanghan'))

    def command(self, name, **args):
        self.session.command(name, args, self.session.revision)
        self.refresh()

    def reload(self):
        data = self.session.export_save(compact=True)
        self.session.load_save(data, self.session.revision)
        self.assertEqual(data, self.session.export_save(compact=True))
        self.refresh()

    def quote(self):
        with grain_units.using(self.s), agriculture.reading_duty(self.g, self.s):
            return merchandise.quotes(self.g, self.s, self.p, self.b, self.a, 'grain', 1,
                                      industry.incoming(self.p), barter=False)

    def buy(self, q):
        self.command('strategy', city=self.b.id, action='industry', op='buy', bid=q, escort=False, aid='')

    def advance(self):
        with grain_units.using(self.s):
            merchandise.advance(self.g, self.s, self.p)
        self.s.turn += 1

    def ledger(self, city):
        return grain_delivery.snapshot(self.g, self.s, self.p)(city)

    def test_opt_in_only(self):
        for value in (0, True, '2', 3):
            self.assertFalse(grain_delivery.compatible(self.s, value))
        self.assertTrue(grain_delivery.compatible(self.s, 1))
        with self.assertRaises(GameError):
            self.command('new', **dict(self.opts, fiscal_balance=3, grain_delivery=1))
        self.command('new', **self.opts)
        self.assertNotIn('grain_delivery', self.s.extension)
        self.assertNotIn('turns', self.quote()[0])
        self.reload()

    def test_reserves_and_same_turn_stale_bid(self):
        self.a.grain = 2500
        q = self.quote()[0]
        self.command(strategic_granary.COMMAND, action='hold', city=self.a.id, amount=2500)
        self.assertEqual(self.ledger(self.a)['free'], 0)
        self.assertFalse(self.quote())
        with self.assertRaises(GameError):
            self.buy(q)
        self.assertEqual(self.a.grain, 2500)
        self.assertFalse(self.p['orders'])

    def test_order_reserves_room_immediately_then_crop_blocks_delivery(self):
        limit = public_granary.capacity(self.g, self.s, self.b)
        self.b.grain = limit - 100
        q = self.quote()[0]
        self.buy(q)
        self.assertEqual(self.ledger(self.b)['incoming'], 100)
        self.assertFalse(self.quote())
        with self.assertRaises(GameError):
            self.buy(q)
        self.assertEqual(len(self.p['orders']), 1)
        self.b.grain = limit
        self.advance()
        self.assertEqual(self.b.grain, limit)
        self.assertEqual(self.p['orders'][0]['reason'], 'warehouse')
        self.assertEqual(self.ledger(self.b)['held'], 100)
        self.assertFalse(self.p['archive'])
        self.b.grain -= 100
        self.advance()
        self.advance()
        self.assertEqual(self.b.grain, limit)
        self.assertEqual(len(self.p['archive']), 1)
        self.assertEqual(self.ledger(self.b)['incoming'], 0)

    def test_two_arrivals_share_only_one_remaining_slot(self):
        self.buy(self.quote()[0])
        self.buy(self.quote()[0])
        cap = public_granary.capacity(self.g, self.s, self.b)
        self.b.grain = cap - 100
        self.advance()
        self.assertEqual(self.b.grain, cap)
        self.assertEqual([o['id'] for o in self.p['orders']], [2])
        self.assertEqual(self.p['orders'][0]['reason'], 'warehouse')

    def test_shared_council_guard_and_index_lifetime(self):
        with agriculture.reading_duty(self.g, self.s), patch.object(
                public_granary, 'headquarters', wraps=public_granary.headquarters) as seats:
            self.ledger(self.b)
            self.ledger(self.a)
            self.assertEqual(seats.call_count, 1)
        self.buy(self.quote()[0])
        before = self.b.grain
        with patch.object(merchandise, 'advance', wraps=merchandise.advance) as tick:
            strategy.settle(self.g, self.s)
            strategy.settle(self.g, self.s)
            self.assertEqual(tick.call_count, 1)
        self.assertEqual(self.b.grain, before + 100)
        self.assertEqual(self.ledger(self.b)['incoming'], 0)

    def test_funded_recall_returns_to_actual_payer_and_waits_for_space(self):
        self.a.grain, self.a.gold, self.b.grain, self.b.gold = 50000, 20000, 0, 0
        counts = Counter(c.owner for c in self.s.cities.values())
        for _ in range(2):
            grain_flow.dispatch(self.g,self.s,self.p,counts,{self.a.id:3},{self.b.id:(2000,500,0)})
        order, = self.p['orders']
        self.assertGreater(order['freightGrant'], 5)
        with agriculture.reading_duty(self.g, self.s):
            self.assertTrue(merchandise.turn_back(self.g, self.s, order))
        self.assertEqual(self.ledger(self.b)['incoming'], 0)
        cap = public_granary.capacity(self.g, self.s, self.a)
        self.a.grain = cap
        self.advance()
        self.assertEqual((self.a.gold,self.b.gold,self.p['carrier']), (19995, 0, 5))
        self.assertEqual(self.ledger(self.a)['waiting'], 300)
        self.a.grain -= 300
        self.advance()
        self.advance()
        self.assertEqual(self.a.grain, cap)
        self.assertFalse(self.p['unclaimed'])
        self.assertEqual(len(self.p['archive']), 1)

    def test_diplomatic_order_is_one_physical_delivery(self):
        b, a = self.s.cities['badong'], self.s.cities['shan']
        with patch.object(workforce, 'index', wraps=workforce.index) as people:
            rows = friendly_trade.offers(self.g,self.s,'shu',[b.id],[a.owner])[a.owner]
            self.assertEqual(people.call_count, 1)
        q = next(q for q in rows if q['resource']=='grain' and q['direction']=='buy')
        with agriculture.reading_duty(self.g, self.s):
            bid = merchandise.quotes(self.g,self.s,self.p,b,a,'grain',1,{},barter=False)[0]
        terms = q['shipping'][0]
        self.assertEqual(terms, grain_delivery.terms(bid))
        self.assertEqual((q['size'], q['rate'], terms['fee'], terms['turns']), (100, 10, 31, 19))
        payload = dict(action='trade',city=b.id,target=a.owner,envoy=b.roster.officer_ids[0],
                       resource='grain',direction='buy',partner_city=a.id,rate=q['rate'],batches=1)
        books = command_books.remaining(self.s, 'shu')
        seller, buyer = (a.gold, a.grain), (b.gold, b.grain)
        with self.assertRaises(GameError):
            self.command('diplomacy', **payload)
        with self.assertRaises(GameError):
            self.command('diplomacy', **payload, shipping=dict(terms, fee=0))
        self.command('diplomacy', **payload, shipping=terms)
        self.reload()
        a, b = self.s.cities[a.id], self.s.cities[b.id]
        self.assertEqual(command_books.remaining(self.s, 'shu'), books - 1)
        self.assertEqual((a.gold, a.grain), (seller[0], seller[1]-100))
        self.assertEqual((b.gold, b.grain), (buyer[0]-41, buyer[1]))
        timeline = defaultdict(Counter)
        grain_delivery.forecast(self.g, self.s, 'shu', timeline)
        with agriculture.reading_duty(self.g, self.s), patch.object(
                grain_delivery, 'remaining_turns', wraps=grain_delivery.remaining_turns) as travel:
            for owner in (a.owner, b.owner, b.owner):
                arrivals = defaultdict(Counter)
                grain_delivery.forecast(self.g, self.s, owner, arrivals, single_owner=True)
                self.assertEqual(arrivals, timeline if owner == b.owner else {})
                self.assertEqual(travel.call_count, int(owner == b.owner))
        self.assertEqual(timeline[b.id], {19:100})
        with patch.object(dynamic_diplomacy, 'record_trade', wraps=dynamic_diplomacy.record_trade) as deals:
            for _ in range(18):
                self.advance()
                self.assertEqual((b.grain, a.gold), (buyer[1], seller[0]))
            self.advance()
            self.advance()
            self.assertEqual(deals.call_count, 1)
        self.assertEqual((b.grain, a.gold), (buyer[1]+100, seller[0]+10))
        self.assertEqual(len(self.p['archive']), 1)

    def test_capture_suppresses_forecast_and_payment(self):
        self.buy(self.quote()[0])
        self.b.owner = 'wei'
        start = self.b.grain
        self.advance()
        self.assertEqual(self.b.grain, start)
        self.assertEqual(self.p['orders'][0]['reason'], 'ownership')
        self.assertEqual(self.ledger(self.b)['incoming'], 0)
        timeline = defaultdict(Counter)
        grain_delivery.forecast(self.g, self.s, 'wei', timeline)
        self.assertFalse(timeline)

    def test_barter_waits_for_both_deliveries(self):
        # Badong buys silk and owes grain plus cash. Inject only silk inventory.
        a, b = self.s.cities['nanjun'], self.s.cities['badong']
        self.p['towns'][a.id]['stock']['silk'] = 3
        with agriculture.reading_duty(self.g, self.s):
            q = next(bid for bid in merchandise.quotes(self.g, self.s, self.p, b, a, 'silk', 1, {})
                     if bid['payment'] == 'grain')
        old = self.p['towns'][b.id]['stock'].get('silk', 0)
        gold = a.gold
        merchandise.dispatch(self.s, self.p, q)
        self.assertEqual(self.ledger(a)['incoming'], 100*q['units'])
        a.grain = public_granary.capacity(self.g, self.s, a)
        for _ in range(q['turns']):
            self.advance()
        self.assertEqual(self.p['orders'][0]['reason'], 'warehouse')
        self.assertEqual(self.p['towns'][b.id]['stock'].get('silk', 0), old)
        self.assertEqual(a.gold, gold)
        a.grain -= 100*q['units']
        self.advance()
        self.assertEqual(self.p['towns'][b.id]['stock']['silk'], old+1)
        self.assertEqual(a.gold, gold+q['cash'])
        self.assertEqual(self.ledger(a)['incoming'], 0)

    def test_break_in_relations_prevents_delivery(self):
        a, b = self.s.cities['shan'], self.s.cities['badong']
        q = merchandise.quotes(self.g, self.s, self.p, b, a, 'grain', 1, {}, barter=False)[0]
        gold, stock = a.gold, b.grain
        merchandise.dispatch(self.s, self.p, q)
        diplomacy._pool(self.s)['relations'][diplomacy._pair(b.owner, a.owner)] = 0
        self.advance()
        self.assertEqual(self.p['orders'][0]['reason'], 'relations')
        self.assertEqual((a.gold, b.grain), (gold, stock))
        self.assertEqual(self.ledger(b)['held'], 100)
        timeline = defaultdict(Counter)
        grain_delivery.forecast(self.g, self.s, b.owner, timeline)
        self.assertFalse(timeline)

    def test_ai_requires_early_receipt_and_reserves_freight(self):
        # Isolate the decision clock. The command and its budget are inspected
        # here, actual authorization and physical delivery are covered above.
        from types import SimpleNamespace
        self.s.phase, self.s.player = 'ai', 'observer'
        b = self.s.cities['badong']
        ai = SimpleNamespace(state=self.s, game=self.g, economy_plans=dict(shu=1),
                             grain_outlooks=dict(shu=1))
        need = {b.id:SimpleNamespace(zero_in=3, first_missing=0, gaps=[(1,0),(2,0),(3,250)])}
        legs = [dict(fee=8, turns=3),dict(fee=10, turns=3),dict(fee=12, turns=3)]
        row = dict(city=b.id, rate=10, size=100, maximum=3, shipping=legs,
                   partner_city='shan', direction='buy', resource='grain')
        with patch.object(friendly_trade, 'offers', return_value={'realm_shan':[row]}), patch.object(
                diplomacy, 'execute') as send:
            self.assertFalse(friendly_trade.emergency_purchase(ai, 'shu', need))
            for leg in legs:
                leg['turns'] = 2
            b.gold = friendly_trade.CASH_FLOOR + 30
            self.assertTrue(friendly_trade.emergency_purchase(ai, 'shu', need))
            send.assert_called_once()
            cmd = send.call_args.args[2]
            self.assertEqual((cmd['batches'], cmd['shipping']), (2, legs[1]))

    def test_headquarters_and_ordinary_warehouse_reject_full_orders(self):
        for _ in range(2):
            saved = self.b.grain
            self.b.grain = public_granary.capacity(self.g, self.s, self.b)
            self.assertFalse(self.quote())
            self.b.grain = saved
            self.a, self.b = self.b, self.a

    def test_sale_excludes_internal_moves(self):
        row = self.s.extension['food']['cities'][self.a.id]
        row['herd'] = row['protected'] + 100
        offers = food_trade.offers(self.g,self.s,self.a.id,'livestock',1,'sell')
        self.assertFalse(any(self.s.cities[b['target']].owner=='shu' for b in offers))


if __name__ == '__main__':
    unittest.main()

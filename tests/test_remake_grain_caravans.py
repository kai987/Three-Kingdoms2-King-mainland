"""Physical market-v2 relief on real campaign routes, including interruption."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import (cattle_routes, city_revenue, civilian_market, command_books, fiscal,
                    grain_caravans, grain_delivery, grain_flow, grain_market, grain_rotation,
                    industry, merchandise, operations, workforce)
from remake.session import CampaignSession


class GrainCaravans(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ss = CampaignSession([ROOT/'game/data/campaigns/200-01.json'], record_journal=False)
        opts = json.loads((ROOT/'docs/verification/kin54/options.json').read_text())[1]
        cls.ss.command('new', dict(opts, faction='observer', seed=2026, difficulty='normal',
                                   lifespan='historical', civilian_market=2), 0)
        cls.opening = cls.ss.export_save(compact=True)

    def setUp(self):
        self.ss.load_save(self.opening, self.ss.revision)
        self.game = self.ss.game
        self.s = self.game.state
        self.pool = industry.pool(self.s)
        self.src, self.dst = self.s.cities['emshi'], self.s.cities['merv']
        self.market = grain_market.row(self.s, self.dst.id)
        self.lots = grain_rotation.ledger(self.s)
        self.dst.gold = self.dst.grain = 0
        grain_rotation.sync(self.s, self.dst)
        grain_market.transfer(self.s, self.dst.id, 'buy', self.market['stock'], channel='household')
        self.lots['cities'][self.src.id]['lots'][0][0] -= 18

    def match(self, need=1800):
        meals = self.s.extension['food']['cities']
        with (patch.dict(meals[self.src.id]['meal'], need=200),
              patch.dict(meals[self.dst.id]['meal'], need=need)):
            return grain_caravans.match(self.game, self.s, self.pool, workforce.index(self.s, self.pool))

    def advance(self, turns=1):
        for _ in range(turns):
            merchandise.advance(self.game, self.s, self.pool)

    def test_isolated_public_import_from_large_realm_and_in_flight_reload(self):
        src, dst, p = self.src, self.dst, self.pool
        self.assertNotEqual(src.owner, dst.owner)
        self.assertGreater(sum(c.owner == src.owner for c in self.s.cities.values()), 2)
        self.assertEqual(sum(c.owner == dst.owner for c in self.s.cities.values()), 1)
        dst.gold = 1800
        before = src.gold, src.grain, dst.gold
        with (patch.object(command_books, 'spend') as spend,
              patch.object(cattle_routes, 'search', wraps=cattle_routes.search) as search,
              patch.object(grain_delivery, 'snapshot', wraps=grain_delivery.snapshot) as snapshot):
            self.assertEqual(self.match(), {src.id, dst.id})
            self.assertEqual((search.call_count, snapshot.call_count, spend.call_count), (1, 1, 0))
        order, = p['orders']
        leg, = order['cargo']
        self.assertNotIn('private', order)
        self.assertTrue(order['escort'])
        self.assertEqual(leg['amount'], 30)
        self.assertEqual((src.gold, src.grain, dst.grain), (before[0], before[1]-3000, 0))
        self.assertEqual(before[2]-dst.gold, order['cash']+leg['fee']+5)
        self.assertGreaterEqual(dst.gold, fiscal.floors(self.s, dst)[0])
        self.assertEqual(grain_delivery.snapshot(self.game, self.s, p)(dst)['incoming'], 3000)
        saved = self.ss.export_save(compact=True)
        self.ss.load_save(saved, self.ss.revision)
        self.assertEqual(self.ss.export_save(compact=True), saved)
        self.advance(4)
        self.assertEqual((dst.grain, src.gold), (3000, before[0]+order['cash']))
        self.assertEqual(len(p['archive']), 1)
        grain_rotation.validate(self.s)

    def test_private_grain_keeps_age_and_never_enters_public_granary(self):
        p, dst = self.pool, self.dst
        initial = city_revenue.purchasing_power(self.s, dst.id)
        self.match()
        order, = p['orders']
        bill = order['private']
        self.assertGreater(bill['margin'], 0)
        self.assertEqual(initial-city_revenue.purchasing_power(self.s, dst.id), bill['retail'])
        self.assertEqual(grain_delivery.snapshot(self.game, self.s, p)(dst)['incoming'], 0)
        cargo = [row[:] for row in self.lots['loads']['trade:1:0']]
        self.assertEqual(cargo[0][0], grain_rotation.month(self.s)-18)
        self.advance(3)
        self.assertEqual(self.market['stock'], 0)
        self.advance(2)
        self.assertEqual((dst.grain, dst.gold, self.market['stock']), (0, 2, 3000))
        self.assertEqual(self.lots['cities'][dst.id]['market'], cargo)
        self.assertNotIn('trade:1:0', self.lots['loads'])
        self.assertEqual(p['market']['stats']['arrived'], 1)
        grain_rotation.validate(self.s)
        grain_market.validate(self.s)

    def test_lost_passage_returns_original_lots_and_releases_purchase(self):
        before = self.src.grain, self.src.gold, self.dst.gold
        power = city_revenue.purchasing_power(self.s, self.dst.id)
        self.match()
        with patch.object(cattle_routes, 'terms', return_value=None):
            self.advance(2)
        self.assertTrue(self.pool['orders'][0]['returning'])
        self.advance(2)
        self.assertEqual((self.src.grain, self.src.gold, self.dst.gold), before)
        self.assertEqual(self.market['stock'], 0)
        self.assertEqual(city_revenue.purchasing_power(self.s, self.dst.id), power)
        self.assertEqual(self.pool['market']['stats']['returned'], 1)
        self.assertEqual(self.pool['market']['stats']['arrived'], 0)
        grain_rotation.validate(self.s)

    def test_autumn_lead_and_processing_reserve(self):
        dst = self.dst
        meal = dict(need=1000)
        dst.grain = 7000
        self.s.month = 8
        self.assertLess(grain_caravans.forecast(self.s, dst, meal, self.market)[1], 0)
        self.s.month = 9
        self.assertGreater(grain_caravans.forecast(self.s, dst, meal, self.market)[1], 0)
        self.s.month = 12
        self.assertLess(grain_caravans.forecast(self.s, dst, meal, self.market)[1], 0)
        # Already above the existing three months of local replenishment.
        grain_rotation.add(self.lots['cities'][dst.id]['lots'],
                           [(grain_rotation.month(self.s), 0, 15000)])
        dst.grain = 15000
        grain_market.transfer(self.s, dst.id, 'sell', 6000)
        dst.grain -= 6000
        account = self.s.extension['taxation']['cities'][dst.id]
        account['last']['mouths'] = 60000
        self.s.extension['food']['cities'][dst.id]['meal']['need'] = 1000
        grain_flow.retail(self.game, self.s, dst, account, True, 0)
        self.assertEqual(self.market['stock'], 3000)

    def test_live_embargo_policy_and_cash_floor(self):
        town = self.pool['towns'][self.src.id]
        self.dst.gold = fiscal.floors(self.s, self.dst)[0]
        with patch.object(cattle_routes, 'terms', return_value=None):
            self.assertFalse(self.match())
        town['exports']['grain'] = dict(reserve=0, limit=0, profit=0, partner='')
        self.assertFalse(self.match())
        town['exports']['grain']['limit'] = 12
        self.s.player = self.src.owner
        with patch.object(operations, 'allowed', return_value=False):
            self.assertFalse(self.match())
        with patch.object(operations, 'allowed', return_value=True):
            self.assertTrue(self.match())
        order, = self.pool['orders']
        self.assertIn('private', order)
        self.assertEqual(order['cargo'][0]['amount'], 12)
        self.assertEqual(town['used']['grain'], 12)
        self.assertFalse(self.match())

    def test_industry_once_and_version_isolation(self):
        with patch.object(grain_caravans, 'match', return_value=set()) as match:
            for _ in range(2):
                industry.tick(self.game, self.s, self.s.extension['strategy_council'], None)
            self.assertEqual(match.call_count, 1)
            self.pool['market']['version'] = 1
            civilian_market.match(self.game, self.s, self.pool, workforce.index(self.s, self.pool))
            self.assertEqual(match.call_count, 1)

    def test_full_civilian_market_does_not_fall_back_to_empty_official_store(self):
        opening = self.src.grain
        self.match()
        # Simulate other supply filling the civilian market before this delivery.
        qty = self.market['capacity']
        grain_rotation.add(self.lots['cities'][self.dst.id]['lots'],
                           [(grain_rotation.month(self.s), 0, qty)])
        self.dst.grain += qty
        grain_market.transfer(self.s, self.dst.id, 'sell', qty)
        self.dst.grain -= qty
        self.advance(4)
        self.assertEqual(self.pool['orders'][0]['reason'], 'warehouse')
        self.assertEqual(self.dst.grain, 0)
        self.assertEqual(self.market['stock'], qty)
        self.assertEqual(self.pool['market']['stats']['arrived'], 0)
        self.advance(10)
        self.assertEqual(self.pool['market']['stats']['returned'], 1)
        self.assertEqual((self.src.grain,self.dst.grain), (opening,0))
        grain_market.validate(self.s)
        grain_rotation.validate(self.s)

    def test_pending_and_protected_stock_excluded_from_a_fresh_read(self):
        self.dst.gold = 1700
        # In January, 9 * 500 minus one refill of 2,674 leaves 1,826.
        self.assertTrue(self.match(500))
        self.assertFalse(self.match(500))
        self.assertEqual(len(self.pool['orders']), 1)
        self.advance(4)
        self.assertFalse(self.match(500))
        self.lots['cities'][self.src.id]['policy'] = 'manual'
        self.assertFalse(self.match())
        self.lots['cities'][self.src.id]['policy'] = 'auto'
        self.assertTrue(self.match())
        self.assertEqual(len(self.pool['orders']), 1)

    def test_bulk_quota_only_for_new_grain_cargo(self):
        self.dst.gold = 1800
        self.match()
        p = self.pool
        self.game.validate(self.s)
        used = p['towns'][self.src.id]['used']
        used['tea'] = 13
        with self.assertRaises(ValueError):
            self.game.validate(self.s)
        del used['tea']
        used['grain'] = 31
        with self.assertRaises(ValueError):
            self.game.validate(self.s)
        used['grain'] = 3
        p['market']['version'] = 1
        with self.assertRaises(ValueError):
            self.game.validate(self.s)

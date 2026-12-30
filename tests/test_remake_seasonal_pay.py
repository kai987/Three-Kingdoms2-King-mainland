"""Seasonal relief, scoped forecast reuse and directed path regression checks."""
import unittest
from unittest.mock import patch
import test_remake_civic as fixture
from remake import (ai_core, city_economy, civic_affairs as civic, civil_staff,
                    domestic, facilities, faction_economy as econ, fiscal, households, payroll,
                    strategic_granary, winter_supply)
from remake.errors import GameError
from remake.session import CampaignSession


class SeasonalPay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.CivicTrial.setUpClass()
        cls.options = dict(fixture.CivicTrial.options, adaptive_payroll=True,
                           historical_women=True, historic_roads=True, han_autonomy=True)
        cls.path = fixture.ROOT / 'game/data/campaigns/234-02.json'
        cls.session = CampaignSession([cls.path], record_journal=False)
        cls.session.command('new', cls.options, 0)
        cls.template = cls.session.game.state.fork_for_turn()

    def setUp(self):
        self.game = self.session.game
        self.state = self.game.state = self.template.fork_for_turn()
        self.city = self.state.cities['hanzhong']
        self.accounts = self.state.extension['taxation']['cities']
        self.row = self.accounts[self.city.id]
        self.counts = self.state.extension[civic.FIELD]['counts']

    def test_unavailable_match_does_not_draw_or_charge(self):
        s = self.state
        pool = s.extension['civil_staff']
        for city, surname in [('qiuci', '白'), ('yanqi', '龍')]:
            home = s.cities[city]
            home.gold = 1000
            for schema in (civil_staff.SCHEMA, civil_staff.PREVIOUS_SCHEMA, civil_staff.REGIONAL_SCHEMA):
                pool['schema'] = schema
                for woman in (False, True):
                    first = dict(female=woman, surname=surname)
                    with self.subTest(city=city, schema=schema, woman=woman):
                        start = pool['next_id']
                        with patch.object(households, 'recruit') as draw, \
                             patch.object(households.command_books, 'spend') as spend:
                            households._marry(self.game, s, home, first, None, False, locations={})
                            with self.assertRaisesRegex(GameError, '無異姓人選'):
                                households._marry(self.game, s, home, first, None, False)
                            draw.assert_not_called()
                            spend.assert_not_called()
                        self.assertEqual((home.gold, pool['next_id']), (1000, start))
                        with patch.object(households, 'recruit', wraps=households.recruit) as draw:
                            number, match = households._seek_offer(self.game, s, home, first | dict(surname='曹'))
                            draw.assert_called_once()
                            self.assertEqual((number, match['name'][0]), (start, surname))

    def test_compatibility_and_invalid_option_rollback(self):
        self.assertEqual(fixture.CivicTrial.template.extension[civic.FIELD]['version'], 1)
        saved = self.session.export_save(compact=True)
        self.session.load_save(saved, self.session.revision)
        self.assertEqual(self.session.game.state.extension[civic.FIELD]['version'], 2)
        self.assertEqual(self.session.export_save(compact=True), saved)
        for extra in ({'adaptive_payroll': 1}, {'civic_affairs': False}):
            with self.assertRaises(GameError):
                self.session.command('new', self.options | extra, self.session.revision)
            self.assertEqual(saved, self.session.export_save(compact=True))

    def test_one_extension_after_regular_relief_and_no_overpayment(self):
        s, c, row = self.state, self.city, self.row
        s.month = 5
        due = payroll.monthly_due(s, c)
        self.assertGreater(due['gold'], 6)
        c.gold = due['gold'] - 6
        c.grain = 20000
        row['settlement'].update(issued=0, covered=1)
        row['stipend'] = dict(batch=100, rate=7, gold=2, grain=29)
        with patch.object(strategic_granary, 'available', return_value=20000), \
                patch.object(city_economy, 'monthly_income', return_value=dict(grain=1043)):
            civic.seasonal_pay(self.game, s, self.accounts, {c.id:due}, {c.id:1000}, [[c.id,'shujun']])
            self.assertEqual(row['stipend'], dict(batch=100, rate=7, gold=5, grain=72))
            self.assertEqual(c.grain, 20000)
            self.assertEqual(self.counts['in_kind_credit'], 3)
            self.assertEqual(self.counts['in_kind_grain'], 43)
            payments = payroll.pay_city(s, c, {}, {})
            self.assertEqual(sum(p['gold_paid'] for p in payments.values()), due['gold'])
            self.assertEqual(c.gold, 0)
            self.assertEqual(c.grain, 20000 - due['grain'] - 72)

    def test_guards_and_reserves(self):
        s, c = self.state, self.city
        c.gold = 0
        self.row['stipend'] = {}
        due = {c.id:dict(gold=3, grain=100)}
        def check(month=4, stock=10000, threat=False, production=1030, linked=True):
            s.month = month
            with patch.object(strategic_granary, 'available', return_value=stock), \
                    patch.object(winter_supply, 'threatened', return_value={c.id} if threat else set()), \
                    patch.object(fiscal, 'commitments', return_value=(0, 300)), \
                    patch.object(facilities, 'market_rate', return_value=10), \
                    patch.object(facilities, '_rule', return_value=100), \
                    patch.object(city_economy, 'monthly_income', return_value=dict(grain=production)):
                groups = [[c.id, 'shujun']] if linked else [[c.id], ['shujun']]
                civic.seasonal_pay(self.game, s, self.accounts, due, {c.id:1000}, groups)
        check(month=9)
        check(month=2)
        check(threat=True)
        check(linked=False)
        check(stock=2400)
        check(stock=2429)  # A partial payment cannot make the payroll whole.
        check(production=1029)  # Local production falls one short.
        due[c.id]['gold'] = payroll.CLERK_GOLD + 1
        check(production=5000)
        due[c.id]['gold'] = 3
        check(month=7, stock=2800)
        self.row['flow']['due'] = 1
        check()
        self.row['flow']['due'] = 0
        with patch.object(s, 'player', c.owner):
            check()
        self.assertEqual(self.counts['in_kind_cities'], 0)
        check(stock=2439)
        self.assertEqual(self.row['stipend']['grain'], 30)
        self.assertEqual(self.counts['in_kind_cities'], 1)

    def test_settlement_guard_and_hardship(self):
        s, c = self.state, self.city
        s.month = 6
        c.gold = 0
        self.row['hungry'] = 1
        with patch.object(civic, 'bridge', wraps=civic.bridge) as bridge, \
                patch.object(civic, 'seasonal_pay', wraps=civic.seasonal_pay) as relief:
            civil_staff.settle_payroll(self.game, s)
            civil_staff.settle_payroll(self.game, s)
            bridge.assert_called_once()
            self.assertLessEqual(relief.call_count, 1)
            if relief.call_count:
                self.assertNotIn(c.id, relief.call_args.args[-2])

    def test_one_income_view_and_fresh_next_read(self):
        g, s = self.game, self.state
        with patch.object(domestic, '_income', wraps=domestic._income) as repeated:
            view = g.view()['catalog']
            self.assertEqual(repeated.call_count, 0)
        self.assertEqual(view['domestic'], domestic.view(g, s))
        s.extension['city_development']['cities'][self.city.id]['population'] //= 2
        new = g.view()['catalog']
        self.assertNotEqual(view['city_development']['cities'][self.city.id]['income'],
                            new['city_development']['cities'][self.city.id]['income'])
        self.assertEqual(new['domestic'], domestic.view(g, s))

    def test_public_granary_schedule_reuses_only_production(self):
        g, s, c = self.game, self.state, self.city
        s.phase = 'ai'
        row = econ.plan(g, s, c.owner).budgets[c.id]
        income = city_economy.monthly_income(g, c.id, s)
        def forecast(held):
            return econ._forecast_batch(g, s, {c.id:(row, {}, held, income, {})}, 9)[c.id]
        with g._strategy_routes(), patch.object(econ, '_forecast_months', wraps=econ._forecast_months) as build:
            first = forecast(0)
            second = forecast(c.grain)
            self.assertEqual(build.call_count, 1)
            self.assertNotEqual(first, second)
            c.reserves += 500
            changed = forecast(c.grain)
            self.assertEqual(build.call_count, 2)
        self.assertEqual(changed, forecast(c.grain))

    def test_reverse_legs_omitted_only_from_single_origin_search(self):
        g = self.game
        rows = [dict(id=i, **{'from':a, 'to':b}) for i, a, b in ((1,'a','b'),(2,'b','c'))]
        calls = []
        def price(raw, a, b):
            calls.append((a,b))
            return dict(distance_km=1), 1
        graph = rows, {}, price
        def walk(src, edges=None):
            return [p for _, p, _ in g._walk_paths(graph,src,'fastest',lambda _:True,edges=edges)]
        self.assertEqual(walk('a')[-1], ['a','b','c'])
        self.assertEqual(calls, [('a','b'),('b','c')])
        edges = {}
        walk('a', edges)
        self.assertEqual(walk('c', edges)[-1], ['c','b','a'])

    @unittest.skipUnless(ai_core.enabled(), 'native march core')
    def test_single_call_per_dated_leg_and_correct_reverse_denial(self):
        g, s = self.game, self.state
        with g._strategy_routes(), patch.object(ai_core,'invoke',wraps=ai_core.invoke) as invoke:
            rows, _, price = g._python_route_graph(s)
            road = next(r for r in rows if r['from']=='yinping' and r['to']=='shujun')
            self.assertTrue(price(road,'yinping','shujun')[0])
            self.assertTrue(price(road,'yinping','shujun')[0])
            self.assertIsNone(price(road,'shujun','yinping')[0])
            self.assertEqual(invoke.call_count, 2)
            s.month += 1
            _, _, price = g._python_route_graph(s)
            self.assertTrue(price(road,'yinping','shujun')[0])
            self.assertEqual(invoke.call_count, 3)

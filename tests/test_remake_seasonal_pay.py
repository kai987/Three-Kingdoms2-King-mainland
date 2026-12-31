"""Seasonal relief, scoped forecast reuse and directed path regression checks."""
import unittest
from unittest.mock import patch
import test_remake_civic as fixture
from remake import (ai_core, city_economy, civic_affairs as civic, civil_staff,
                    domestic, facilities, faction_economy as econ, fiscal, households, local_finance, payroll,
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

    @unittest.skipUnless(ai_core.enabled(), 'native march core')
    def test_mixed_storage_quotes_match_scalar_and_refresh_after_repair(self):
        g, s, c = self.game, self.state, self.city
        s.phase = 'ai'
        budgets = econ.plan(g, s, c.owner).budgets
        jobs, limits = {}, {}
        for i, key in enumerate(list(budgets)[:6]):
            jobs[key] = (budgets[key], {1: 2000, 12: 150}, i * 50,
                         city_economy.monthly_income(g, key, s), {3: 4000})
            limits[key] = i * 700
        self.assertGreaterEqual(len(jobs), 4)
        def scalar():
            return {key: econ._forecast(g, s, s.cities[key], row, inbound, held, 9, income, docks,
                                       limit=limits[key])
                    for key, (row, inbound, held, income, docks) in jobs.items()}

        with g._strategy_routes(), patch.object(econ.public_granary, 'enabled', return_value=True), \
                patch.object(econ.public_granary, 'capacity', side_effect=lambda g, s, c, seats: limits[c.id]), \
                patch.object(ai_core, 'invoke', wraps=ai_core.invoke) as invoke:
            expected = scalar()
            first = econ._forecast_batch(g, s, jobs, 9)
            self.assertEqual(first, expected)
            key = next(iter(jobs))
            first[key].balances.clear()
            self.assertEqual(econ._forecast_batch(g, s, jobs, 9), expected)
            self.assertEqual(invoke.call_count, 1)
            limits[key] = 1000000
            self.assertEqual(econ._forecast_batch(g, s, jobs, 9), scalar())
            self.assertEqual(invoke.call_count, 2)
            self.assertEqual(len(invoke.call_args.kwargs['cities']), 1)

    @unittest.skipUnless(ai_core.enabled(), 'native march core')
    def test_rally_forest_is_shared_only_for_the_same_access_and_month(self):
        from remake.strategic_ai import StrategicAI
        g, s = self.game, self.state
        owner = self.city.owner
        cities = [c for c in s.cities.values() if c.owner == owner]
        self.assertGreaterEqual(len(cities), 12)
        a = StrategicAI(g, s)
        target = self.city
        donors = [c for c in cities if c != target][:5]
        modes = ('land', 'fastest')
        expected = {(c.id, m): g._travel_path(s, c.id, target.id, owner, m) for c in donors for m in modes}
        with g._strategy_routes(), patch.object(ai_core, 'invoke', wraps=ai_core.invoke) as calls:
            def check():
                batch = {}
                for c in donors:
                    a.rally_quotes(c, target, batch)
                    for m in modes:
                        self.assertEqual(a.quote(c, target, m, adjacent=False), expected[c.id, m])
            check()
            check()
            forests = [call for call in calls.call_args_list if call.args[0] == 'supply_forest']
            self.assertEqual(len(forests), 1)
            s.month += 1
            for c in donors:
                a.rally_quotes(c, target, {})
            self.assertEqual(sum(call.args[0] == 'supply_forest' for call in calls.call_args_list), 2)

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

    def test_district_trial_needs_opt_in_and_preserves_month_guard(self):
        session = CampaignSession([self.path], record_journal=False)
        with self.assertRaises(GameError):
            session.command('new', fixture.CivicTrial.options | {'local_finance': True}, 0)
        session.command('new', self.options | {'local_finance': True}, 0)
        saved = session.export_save(compact=True)
        session.load_save(saved, session.revision)
        self.assertEqual(saved, session.export_save(compact=True))
        g = session.game
        s = g.state
        self.assertEqual(s.extension[civic.FIELD]['version'], 3)
        s.month = 5
        with patch.object(local_finance, 'settle', wraps=local_finance.settle) as clear:
            civil_staff.settle_payroll(g, s)
            civil_staff.settle_payroll(g, s)
            clear.assert_called_once()
        self.assertNotIn('district_gold', self.counts)

    def test_grant_is_debited_in_grain_and_never_becomes_cash(self):
        g, s, c = self.game, self.state, self.city
        civic.configure(s, adaptive=True, local=True)
        counts = s.extension[civic.FIELD]['counts']
        d = s.cities['shujun']
        self.assertEqual(d.owner, c.owner)
        s.month = 12
        bills = {x.id:payroll.monthly_due(s, x) for x in (c,d)}
        d.gold = bills[d.id]['gold'] + 20
        d.grain = 100000 + bills[d.id]['grain']
        cash, grain = d.gold, d.grain
        c.grain = 1000 + bills[c.id]['grain']
        c.gold = bills[c.id]['gold'] - 4
        self.row['settlement']['covered'] = 1
        group = [[c.id,d.id]]

        def clear(groups=group, danger=(), hold=0):
            with patch.object(winter_supply, 'threatened', return_value=set(danger)), \
                    patch.object(strategic_granary, 'available', side_effect=lambda s,x:x.grain), \
                    patch.object(city_economy, 'civilian_grain', return_value=1000), \
                    patch.object(fiscal, 'commitments', return_value=(0,hold)), \
                    patch.object(facilities, 'market_rate', return_value=7), \
                    patch.object(facilities, '_rule', return_value=100):
                local_finance.settle(g,s,self.accounts,bills,groups,{})

        clear([[c.id],[d.id]])
        clear(danger=[d.id])
        clear(hold=99000)
        with patch.object(s, 'player', c.owner):
            clear()
        c.gold -= 3
        clear()
        c.gold += 3
        self.assertEqual((d.grain, self.row['settlement']['covered']), (grain,1))
        from remake import granary_safety, public_granary
        with patch.object(granary_safety, 'enabled', return_value=True), \
                patch.object(granary_safety, 'site', return_value={'durability': 99}) as site, \
                patch.object(public_granary, 'capacity', return_value=100000) as capacity:
            clear()
            capacity.assert_not_called()
            site.return_value = {'durability': 100}
            capacity.return_value = 120000
            clear()
            self.assertEqual((d.grain, self.row['settlement']['covered']), (grain,1))
            capacity.return_value = 100000
            clear()
            self.assertEqual(capacity.call_count, 2)
        self.assertEqual((counts['district_grants'], counts['district_gold'], counts['district_grain']), (1,3,43))
        self.assertEqual((d.grain,d.gold), (grain-43,cash))
        self.assertEqual(self.accounts[d.id]['settlement']['paid'], 3)
        self.assertEqual(self.row['settlement']['covered'], 4)
        payments = payroll.pay_city(s,c,{},{})
        self.assertEqual(sum(r['gold_paid'] for r in payments.values()), bills[c.id]['gold'])
        self.assertEqual((c.gold,c.grain), (0,1000))

    def test_buffer_counts_only_real_receipts_and_peak_deficit_across_new_year(self):
        g,s,c = self.game,self.state,self.city
        s.month = 11
        self.row['last'] = dict(accepted=1000, loan=100, paid=200)
        with patch.object(city_economy, 'monthly_income', side_effect=[dict(grain=v) for v in (2000,100,2000)]) as quote, \
                patch.object(local_finance.winter_agriculture, 'planning_enabled', return_value=False):
            self.assertEqual(local_finance._buffer(g,s,c.id,self.row,500), 1200)
            self.assertEqual([call.kwargs['date'] for call in quote.call_args_list],
                             [(s.year,12),(s.year+1,1),(s.year+1,2)])
        self.row['last']['loan'] = 800
        self.assertEqual(local_finance._buffer(g,s,c.id,self.row,500), 1500)

    def test_equal_physical_quote_reuses_balance_but_not_mutable_results(self):
        g,s,c = self.game,self.state,self.city
        s.phase = 'ai'
        row = econ.plan(g,s,c.owner).budgets[c.id]
        income = city_economy.monthly_income(g,c.id,s)
        c.grain = 0
        def get(inbound=None, docks=None, held=0):
            return econ._forecast_batch(g,s,{c.id:(row, inbound or {}, held, income, docks)},9)[c.id]
        with g._strategy_routes(), patch.object(econ, 'balance', wraps=econ.balance) as compute, \
                patch.object(econ.public_granary, 'capacity', return_value=5000) as capacity:
            first = get({1:4000})
            copy = get({1:4000})
            copy.balances.clear()
            self.assertEqual(first, get({1:4000}))
            self.assertEqual(compute.call_count, 1)
            before = get(docks={1:4000})
            self.assertNotEqual(before.gaps[0], first.gaps[0])
            capacity.return_value = 1000
            self.assertEqual(get(docks={1:4000}).storage_limit, 1000)
            c.grain = 10000
            self.assertGreater(get().balances[0], get(held=9000).balances[0])
            self.assertEqual(compute.call_count, 5)

    def test_production_basis_lives_for_one_read_only_plan(self):
        game, state, key = self.game, self.state, self.city.id
        row = state.extension['city_development']['cities'][key]

        @city_economy.production_quote
        def read(game, state):
            first = city_economy.production_basis(game, state, key, row)
            self.assertIs(first, city_economy.production_basis(game, state, key, row))
            return first

        prior = read(game, state)
        row['population'] += 10
        self.assertNotEqual(prior, read(game, state))
        self.assertEqual(read(game, state), city_economy.production_basis(game, state, key, row))

    @unittest.skipUnless(ai_core.enabled(), 'compiled forecast core required')
    def test_policy_batch_is_fresh_after_a_change_of_troops_and_storage(self):
        game, state, city = self.game, self.state, self.city
        state.phase = 'ai'
        with game._strategy_routes(), patch.object(ai_core, 'invoke', wraps=ai_core.invoke) as call:
            def read():
                return econ.plan(game, state, city.owner)
            first = read()
            batches = [c.kwargs['cities'] for c in call.call_args_list if c.args[0]=='city_grain_forecasts']
            self.assertEqual(len(batches), 1)
            self.assertTrue(all('policy' in row for row in batches[0]))
            self.assertEqual(first.budgets, read().budgets)
            self.assertEqual(sum(c.args[0]=='city_grain_forecasts' for c in call.call_args_list), 1)
            city.grain //= 2
            city.reserves += 500
            second = read()
            self.assertNotEqual(first.budgets[city.id], second.budgets[city.id])
        with patch.object(ai_core, 'enabled', return_value=False):
            reference = read()
        self.assertEqual(reference.budgets, second.budgets)
        self.assertEqual(reference.cities, second.cities)

    def test_independent_forecast_memo_expires_on_date_and_production_change(self):
        g,s,c = self.game,self.state,self.city
        memo = {}
        def project():
            return econ.plan(g,s,c.owner,forecast_memo=memo).cities[c.id]
        with patch.object(econ, '_forecast_batch', wraps=econ._forecast_batch) as batch:
            self.assertEqual(project(),project())
            self.assertNotIn(c.id, batch.call_args.args[2])
            s.month += 1
            project()
            self.assertIn(c.id, batch.call_args.args[2])
            c.reserves += 1000
            self.assertEqual(project(), econ.plan(g,s,c.owner).cities[c.id])
            self.assertIn(c.id, batch.call_args_list[-2].args[2])

    def test_idle_scheduler_handoff_ends_at_first_civic_order(self):
        from remake import city_development, transport_coordination as coord
        g, s, c = self.game, self.state, self.city
        s.phase = 'ai'
        self.assertTrue(coord.enabled(s))

        class StopAfterQuote(Exception):
            pass

        def observe(stabilize, calls):
            with g._strategy_routes(), patch.object(coord, '_discover', return_value=([], {}, {})), \
                    patch.object(city_development, 'stabilize', side_effect=stabilize), \
                    patch.object(econ, 'plan', wraps=econ.plan) as quote, \
                    patch.object(domestic, 'run_automatic', side_effect=StopAfterQuote) as use:
                with self.assertRaises(StopAfterQuote):
                    domestic.finish_faction_turn(g, s, c.owner)
                self.assertEqual(quote.call_count, calls)
                return use.call_args.kwargs['economy_plan'].budgets[c.id]['stock']

        def spend(*_):
            c.grain -= 77
            return True

        initial = observe(lambda *_:None, 1)
        s.turn += 1  # A new followup can hand off a quote once, then the phase guard applies.
        self.assertEqual(observe(spend, 2), initial-77)
        self.assertEqual(observe(lambda *_:None, 1), initial-77)

    def test_in_kind_payment_respects_unfunded_quarter_and_earmarked_stores(self):
        s, c, row = self.state, self.city, self.row
        civic.configure(s, adaptive=True, local=True)
        s.month = 4
        c.gold = 1
        c.grain = 5000
        due = {c.id:dict(gold=5,grain=100)}
        row['last'] = dict(accepted=1000)
        with patch.object(city_economy, 'civilian_grain', return_value=900), \
                patch.object(fiscal, 'commitments', return_value=(0,200)), \
                patch.object(strategic_granary, 'available', return_value=2340) as free, \
                patch.object(facilities, '_rule', return_value=100), \
                patch.object(facilities, 'market_rate', return_value=10), \
                patch.object(winter_supply, 'threatened', return_value=set()), \
                patch.object(city_economy, 'monthly_income', return_value=dict(grain=800)) as harvest:
            def quote():
                local_finance.settle(self.game,s,self.accounts,due,[[c.id]],{})
            quote()
            self.assertFalse(row['stipend'])
            harvest.return_value = dict(grain=1000)
            free.return_value = 2339
            quote()
            self.assertFalse(row['stipend'])
            free.return_value = 2340
            from remake import granary_safety
            with patch.object(granary_safety, 'enabled', return_value=True), \
                    patch.object(granary_safety, 'site', return_value={}):
                due[c.id]['gold'] = 7
                free.return_value = 3000
                quote()
                self.assertFalse(row['stipend'])
                due[c.id]['gold'] = 5
                free.return_value = 2340
                quote()
            self.assertEqual(row['stipend'], dict(gold=4,grain=40,batch=100,rate=10))
            self.assertEqual(c.grain,5000)


class DistrictBudget(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from test_remake_granary_resilience import open_session
        cls.ss = open_session(adaptive_payroll=True, local_finance=True, district_budget=True, grain_rotation=True)
        cls.saved = cls.ss.export_save(compact=True)

    def setUp(self):
        self.ss.load_save(self.saved, self.ss.revision)
        self.g = self.ss.game
        self.s = self.g.state
        self.c = self.s.cities['hanzhong']
        self.accounts = self.s.extension['taxation']['cities']
        self.row = self.accounts[self.c.id]
        self.book = self.s.extension['civic_affairs']
        self.receipts = self.s.extension['city_revenue']['cities'][self.c.id]

    def test_opt_in_and_single_clearing_after_reload(self):
        from test_remake_granary_resilience import OPTIONS
        self.assertEqual(self.book['version'], 4)
        self.assertEqual(self.saved, self.ss.export_save(compact=True))
        for bad in (dict(district_budget=True), dict(adaptive_payroll=True, local_finance=True, district_budget=1)):
            with self.assertRaises(GameError):
                self.ss.command('new', OPTIONS | bad, self.ss.revision)
            self.assertEqual(self.saved, self.ss.export_save(compact=True))
        self.s.month = 5
        with patch.object(local_finance, 'settle', wraps=local_finance.settle) as settle:
            civil_staff.settle_payroll(self.g, self.s)
            cash = self.c.gold, self.c.grain
            civil_staff.settle_payroll(self.g, self.s)
            self.assertEqual((self.c.gold, self.c.grain), cash)
            settle.assert_called_once()

    def test_cash_reserve_uses_current_debt_and_real_receipts(self):
        def spend():
            return local_finance.purchase_budget(self.s, self.c, self.row, 100, 500)
        self.receipts['previous'] = {}
        self.assertEqual(spend(), 0)
        self.receipts['previous']['gold'] = 400
        self.assertEqual(spend(), 125)
        self.receipts['previous']['gold'] = 70
        self.assertEqual(spend(), 35)
        self.c.gold = 100000
        self.assertTrue(local_finance.can_expand(self.s, self.c, 100))
        self.book['loans'][self.c.id] = 1
        self.assertFalse(local_finance.can_expand(self.s, self.c, 100))
        self.assertEqual(spend(), 0)
        del self.book['loans'][self.c.id]
        self.row['flow']['due'] = 1
        self.assertEqual(spend(), 0)
        self.row['flow']['due'] = 0
        self.c.gold = 480
        self.assertFalse(local_finance.can_expand(self.s, self.c, 100, 1))
        self.assertTrue(local_finance.can_expand(self.s, self.c, 100))

    def test_only_realized_services_can_be_taxed(self):
        from remake import city_revenue
        self.c.gold = 0
        self.assertEqual(city_revenue.assessment(self.s, self.c.id, 100), 0)
        self.receipts['current']['craft'] = 47
        self.assertEqual(city_revenue.assessment(self.s, self.c.id, 100), 47)
        self.receipts['current']['mine'] = 33
        self.assertEqual(city_revenue.assessment(self.s, self.c.id, 100), 50)
        self.c.gold = 200
        self.assertEqual(city_revenue.assessment(self.s, self.c.id, 100), 25)
        self.c.gold = 0
        with patch.object(self.s, 'player', self.c.owner):
            self.assertEqual(city_revenue.assessment(self.s, self.c.id, 100), 25)

    def test_larger_grant_stays_in_district_and_debits_physical_lots(self):
        from remake import public_granary, grain_rotation
        c, d, s = self.c, self.s.cities['shujun'], self.s
        bills = {x.id: payroll.monthly_due(s, x) for x in (c, d)}
        c.grain, c.gold = bills[c.id]['grain']+10, bills[c.id]['gold']-12
        d.gold = bills[d.id]['gold'] + 30
        d.grain = 80000
        grain_rotation.sync(s,d)
        cash = c.gold, d.gold
        with patch.object(winter_supply, 'threatened', return_value=set()), \
                patch.object(public_granary, 'capacity', return_value=120000), \
                patch.object(strategic_granary, 'available', side_effect=lambda state,x:x.grain), \
                patch.object(city_economy, 'civilian_grain', return_value=1000), \
                patch.object(facilities, 'market_rate', return_value=10), \
                patch.object(facilities, '_rule', return_value=100):
            local_finance.settle(self.g, s, self.accounts, bills, [[c.id], [d.id]], {})
            self.assertEqual(self.row['settlement']['covered'], 0)
            local_finance.settle(self.g, s, self.accounts, bills, [[c.id, d.id]], {})
            self.assertEqual(self.row['settlement']['covered'], 12)
        self.assertEqual(cash, (c.gold, d.gold))
        self.assertEqual(self.accounts[d.id]['settlement']['paid'], 12)
        self.assertEqual(d.grain, 80000-120)
        self.assertEqual(grain_rotation.total(grain_rotation.ledger(s)['cities'][d.id]['lots']), d.grain)

    def test_crowded_crisis_follows_owner_receipts_and_uncached_garrison(self):
        from remake import city_revenue
        s, city = self.s, self.c
        # Use real officer references and the live payroll cursor. The
        # isolated test discards the altered roster on the next setUp.
        officers = list(s.officers)[:30]
        city.roster.officer_ids[:] = officers
        city.gold = 0
        for key in officers:
            s.officers[key].troops = 0
        city.reserves = 2998
        debt = {str(k):dict(owner=city.owner) for k in officers}
        s.extension['payroll'] = dict(shortfalls=debt)
        self.receipts['current']['craft'] = 87

        def levy(key=city.id):
            income = dict(reserves=35)
            city_economy._levy(s, key, income)
            return income['reserves']

        self.assertEqual(levy(), 2)
        self.assertEqual(levy('absent'), 35)
        self.assertEqual(city_revenue.assessment(s, city.id, 100), 87)
        s.officers[officers[0]].troops = 3
        self.assertEqual(levy(), 0)
        debt[str(officers[0])]['owner'] = 'neutral'
        self.assertEqual(levy(), 35)
        self.assertEqual(city_revenue.assessment(s, city.id, 100), 50)
        debt[str(officers[0])]['owner'] = city.owner
        with patch.object(s, 'player', city.owner):
            self.assertEqual(levy(), 35)
        self.book['version'] = 3
        self.assertEqual(levy(), 35)

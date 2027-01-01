"""Use real v4 inventories, seeded AI, ordinary command and payroll paths."""
from unittest import TestCase
from unittest.mock import patch

from test_remake_granary_resilience import open_session
from remake import (city_economy, city_revenue, civil_staff, diplomacy_ai, fiscal,
                    grain_market, grain_rotation, industry, local_finance, payroll, strategic_granary, winter_supply)
from remake.strategic_ai import StrategicAI


class ReliefTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = open_session(adaptive_payroll=True, local_finance=True, district_budget=True,
                                   grain_rotation=True)
        cls.saved = cls.session.export_save(compact=True)

    def setUp(self):
        self.session.load_save(self.saved, self.session.revision)
        self.game = self.session.game
        self.s = self.game.state
        self.a = self.s.cities['hanzhong']
        self.b = self.s.cities['shujun']
        self.assertEqual(self.a.owner, self.b.owner)
        self.assertNotEqual(self.s.player, self.a.owner)
        self.group = [[self.a.id, self.b.id]]
        self.rows = self.s.extension['taxation']['cities']
        self.bills = {c.id: payroll.monthly_due(self.s, c) for c in (self.a, self.b)}
        self.lots = grain_rotation.ledger(self.s)['cities']

    def test_district_sales_pay_households_only_once(self):
        a, b, s = self.a, self.b, self.s
        due = self.bills
        gap = min(6, due[a.id]['gold'])
        self.assertGreater(gap, 0)
        a.gold = due[a.id]['gold']-gap
        old = a.gold, b.gold
        store = industry.pool(s)['towns'][b.id]
        store['stock'] = {'silk': 3}
        store['exports']['silk'] = dict(reserve=2, limit=1, profit=0, partner=None)
        with patch.object(winter_supply, 'threatened', return_value=set()), \
                patch.object(city_revenue, '_post_sale', wraps=city_revenue._post_sale) as sale:
            for _ in range(2):
                local_finance.district_sales(s, self.rows, due, self.group)
            sale.assert_called_once()
        price = city_revenue.PRICES['silk']
        self.assertEqual(store['stock']['silk'], 2)
        self.assertEqual((a.gold, b.gold), (old[0], old[1]+price-gap))
        self.assertEqual(self.rows[b.id]['flow']['raised'], price)
        self.assertEqual(self.rows[b.id]['settlement']['paid'], gap)
        self.assertEqual(self.rows[a.id]['settlement']['covered'], gap)

    def test_household_collection_requires_safe_uncommitted_young_grain(self):
        a, b, s = self.a, self.b, self.s
        due = self.bills
        a.grain = 0
        now = grain_rotation.month(s)
        keep = due[b.id]['grain']
        amount = min(11, due[a.id]['grain'])
        self.assertGreater(amount, 0)
        b.grain = keep + 6 * (1000 + keep) + amount
        old = b.grain - amount - keep
        self.lots[b.id]['lots'] = [[now-24, 0, old], [now-23, 0, amount+keep]]
        initial = b.grain
        def settle():
            local_finance.family_rations(self.game, s, self.rows, due, self.group, {})
        with patch.object(winter_supply, 'threatened', return_value={a.id}) as danger, \
                patch.object(fiscal, 'commitments', return_value=(0, 0)) as reserved, \
                patch.object(strategic_granary, 'available', return_value=b.grain//2), \
                patch.object(city_economy, 'civilian_grain', return_value=1000):
            settle()
            danger.return_value = {b.id}
            settle()
            danger.return_value = set()
            reserved.return_value = (0, amount)
            settle()
            self.assertEqual((b.grain, a.grain), (initial, 0))
            reserved.return_value = (0, 0)
            settle()
            self.assertEqual(danger.call_count, 4)
        self.assertEqual(self.lots[b.id]['lots'], [[now-24, 0, old], [now-23, 0, keep]])
        self.assertEqual(self.rows[b.id]['settlement']['grain_drawn'], amount)
        self.assertEqual(self.rows[a.id]['settlement']['grain_covered'], amount)
        receipts = payroll.pay_city(s, a, {}, {})
        self.assertEqual(sum(r['grain_paid'] for r in receipts.values()), amount)
        self.assertEqual((a.grain, b.grain), (0, initial-amount))
        payroll.pay_city(s, b, {}, {})
        self.assertEqual(b.grain, old)
        self.assertEqual(self.lots[b.id]['lots'], [[now-24, 0, old]])

    def test_payroll_guard_and_legacy_opt_out(self):
        s, g = self.s, self.game
        s.month = 5
        with patch.object(local_finance, 'district_sales', wraps=local_finance.district_sales) as sale, \
                patch.object(local_finance, 'family_rations', wraps=local_finance.family_rations) as ration:
            civil_staff.settle_payroll(g, s)
            stocks = [(c.gold, c.grain) for c in s.cities.values()]
            civil_staff.settle_payroll(g, s)
            self.assertEqual(stocks, [(c.gold, c.grain) for c in s.cities.values()])
            s.month += 1
            s.extension['civic_affairs']['version'] = 3
            civil_staff.settle_payroll(g, s)
            sale.assert_called_once()
            ration.assert_called_once()

    def test_reinforcement_paths_are_dated_and_independent(self):
        g, s, a = self.game, self.s, self.a
        ai = StrategicAI(g, s)
        dests = [self.b, next(c for c in s.cities.values() if c.owner == a.owner and c not in (a, self.b))]
        modes = ('land', 'fastest')
        expected = {(c.id, m): g._travel_path(s, a.id, c.id, a.owner, m) for c in dests for m in modes}
        with g._strategy_routes(), patch.object(g, '_walk_paths', wraps=g._walk_paths) as search:
            for c in dests:
                ai.rally_quotes(a, c, {})
                for m in modes:
                    self.assertEqual(ai.quote(a, c, m, adjacent=False), expected[c.id, m])
            self.assertEqual(search.call_count, 2)
            owner = self.b.owner
            self.b.owner = 'neutral'
            ai.rally_quotes(a, self.b, {})
            self.assertIsNone(ai.quote(a, self.b, 'land', adjacent=False))
            self.assertEqual(search.call_count, 2)
            self.b.owner = owner
            s.month += 1
            ai.rally_quotes(a, self.b, {})
            self.assertEqual(search.call_count, 4)
            self.assertEqual(ai.quote(a, self.b, 'land', adjacent=False),
                             g._travel_path(s, a.id, self.b.id, a.owner, 'land'))

    def test_garrison_keeps_real_troops_and_rechecks_rival(self):
        from remake import realm_support, historical_campaigns, han_court
        ai = StrategicAI(self.game, self.s)
        ai.endgame = False
        target = next(c for c in self.s.cities.values() if c.owner not in (self.a.owner, 'neutral'))
        ids = list(self.s.officers)[:8]
        for key in ids:
            self.s.officers[key].troops = 100
        ai.small_realms = {self.a.owner}
        with patch.object(historical_campaigns, 'hold_longyou_garrison', return_value=False), \
                patch.object(han_court, 'reserved_ruler', return_value=None), \
                patch.object(realm_support, 'guard', return_value=0), \
                patch.object(ai, 'available', return_value=ids), \
                patch.object(ai, 'threat', return_value=0) as threat:
            self.assertEqual(len(ai.army(self.a, target.id)), 4)
            ai.small_realms.clear()
            self.assertEqual(len(ai.army(self.a, target.id)), 6)
            target.owner = 'neutral'
            self.assertEqual(len(ai.army(self.a, target.id)), 8)
            self.assertEqual(threat.call_count, 3)

    def test_empty_allied_front_does_not_project_a_factions_food(self):
        ai = StrategicAI(self.game, self.s)
        with patch.object(ai, 'grain_outlook', return_value=(None, {})) as expense, \
                patch.object(diplomacy_ai.command_books, 'can_spend', return_value=True):
            target = dict(id=self.a.owner, attack_cities=[])
            self.assertIsNone(diplomacy_ai._request_target(ai, target, set(), set(), [self.a], set()))
            expense.assert_not_called()

    def test_yield_reuse_does_not_hide_seasons_or_changes_in_population(self):
        g, s = self.game, self.s
        dates = [(235, 1), (235, 2), (235, 5), (235, 6), (235, 7)]
        for key, count in [('shujun', 1), ('wuwei', 3)]:
            def income(date):
                return city_economy._normal_income(g, key, s, date, None)
            expected = [income(date) for date in dates]
            with g._strategy_routes(), patch.object(city_economy, '_monthly_base_income',
                                                    wraps=city_economy._monthly_base_income) as base:
                self.assertEqual([income(date) for date in dates], expected)
                self.assertEqual(base.call_count, count, key)
                s.extension['city_development']['cities'][key]['population'] += 15000
                changed = income(dates[-1])
                self.assertEqual(base.call_count, count + 1, key)
            self.assertEqual(changed, income(dates[-1]))

    def test_merchant_grain_is_paid_once_with_real_stock_and_age(self):
        from remake import grain_market
        s, a, b, due = self.s, self.a, self.b, self.bills
        a.grain = 0
        grain_rotation.sync(s, a)
        keep = 2 * due[b.id]['gold'] + 10
        b.gold = keep
        market = grain_market.row(s, a.id)
        reserve = market['monthly_supply']
        amount = min(7, due[a.id]['grain'] - 1)
        self.assertGreater(amount, 1)
        market['stock'] = reserve + amount + 1
        now = grain_rotation.month(s)
        self.lots[a.id]['market'] = [[now-24, 2, reserve+1], [now-23, 2, amount]]
        def buy():
            local_finance._market_rations(self.game, s, self.group[0], self.rows, due,
                                           {a.id: due[a.id]['grain']})
        with patch.object(fiscal, 'commitments', return_value=(0, 0)):
            buy()
            self.assertEqual(a.grain, 0)
            b.gold += 10
            buy()
            buy()
        self.assertEqual(self.lots[a.id]['lots'], [[now-23, 2, amount]])
        self.assertEqual(market['stock'], reserve+1)
        cost = keep + 10 - b.gold
        self.assertTrue(0 < cost <= 10)
        self.assertEqual(self.rows[b.id]['flow']['paySent'], cost)
        for key in ('payCost', 'payAid'):
            self.assertEqual(self.rows[a.id]['flow'][key], cost)
        self.assertEqual(self.rows[a.id]['flow']['payGrain'], amount)
        self.assertEqual(sum(r['grain_paid'] for r in payroll.pay_city(s, a, {}, {}).values()), amount)
        self.assertFalse(self.lots[a.id]['lots'])

    def test_staffing_pressure_is_monthly_and_uses_current_roster(self):
        s, city = self.s, self.a
        s.day = 1
        city.gold = 500
        with patch.object(payroll, 'monthly_due', return_value={'gold': 100}) as due:
            city.roster.officer_ids[:] = list(range(19))
            self.assertFalse(winter_supply.pressure(s, city, {}))
            city.roster.officer_ids.append(19)
            self.assertTrue(winter_supply.pressure(s, city, {}))
            city.gold += 100
            self.assertFalse(winter_supply.pressure(s, city, {}))
            city.gold = 0
            s.day = 11
            self.assertFalse(winter_supply.pressure(s, city, {}))
            self.assertEqual(due.call_count, 3)

    def test_opening_reserve_keeps_lots_money_and_donor_floor(self):
        from remake import opening_reserves, public_granary
        a,b = self.a, self.b
        links = {a.id:{b.id}, b.id:{a.id}}
        now = grain_rotation.month(self.s)
        a.grain, a.gold = 0, 0
        b.grain, b.gold = 24 * (1000 + self.bills[b.id]['grain']) + 1277, 100000
        self.lots[a.id]['lots'] = []
        self.lots[b.id]['lots'] = [[now-15,0,500], [now-2,1,b.grain-500]]
        cash, food = b.gold, b.grain
        with patch.object(opening_reserves,'_network',return_value=(links,set())) as graph, \
                patch.object(public_granary,'headquarters',return_value={b.owner:b.id}), \
                patch.object(fiscal,'commitments',return_value=(0,0)), \
                patch.object(grain_rotation,'monthly_need',return_value=1000) as quote, \
                patch.object(strategic_granary,'available',side_effect=lambda s,c:c.grain):
            opening_reserves.allocate(self.game,self.s,2)
            graph.assert_called_once()
            self.assertEqual(quote.call_count,2)
        self.assertEqual((a.gold+b.gold,a.grain+b.grain),(cash,food))
        self.assertGreaterEqual(a.gold,3*self.bills[a.id]['gold'])
        self.assertEqual(a.grain,777)
        self.assertEqual(self.lots[a.id]['lots'],[[now-15,0,500],[now-2,1,277]])
        self.assertEqual(self.lots[b.id]['lots'],[[now-2,1,food-777]])

    def test_isolated_treasury_excludes_one_way_blocked_and_foreign_links(self):
        from remake import opening_reserves,route_network
        a,b = self.a, self.b
        foreign = next(c for c in self.s.cities.values() if c.owner not in (a.owner,'neutral'))
        routes = [{'id':str(i),'from':a.id,'to':c.id,'one_way':i==0}
                  for i,c in enumerate((b,b,b,foreign))]
        a.grain,a.gold = 0,0
        self.lots[a.id]['lots']=[]
        old=(b.grain,b.gold)
        with patch.object(self.game,'_known_routes',return_value=routes), \
                patch.object(route_network,'denied',return_value={'1','2'}) as permits:
            opening_reserves.allocate(self.game,self.s,2)
            permits.assert_called_once_with(self.game,self.s,a.owner)
            self.assertEqual((a.grain,a.gold,b.grain,b.gold),(0,0,*old))
            permits.return_value={'2'}
            links, front=opening_reserves._network(self.game,self.s)
            self.assertEqual(links[a.id],{b.id})
            self.assertEqual(front,{a.id,foreign.id})

    def test_phase_groups_transit_once_per_occupation_snapshot(self):
        from types import SimpleNamespace
        from remake import route_network
        class Counter(dict):
            scans=0
            def items(self):
                self.scans+=1
                return super().items()
        control=Counter(pass1=('a','b','c'),pass2=('a','b','c','d'))
        data=dict(transit_control=control)
        game=SimpleNamespace(catalog=SimpleNamespace(data=data),_ai_routes=(data,{}))
        state=SimpleNamespace(extension={},cities={k:SimpleNamespace(owner=k) for k in 'abcd'})
        def denied(owner, allowed):
            return route_network.denied(game,state,owner,permitted=frozenset(allowed))
        self.assertEqual(denied('a','ac'),{'pass2'})
        self.assertEqual(denied('b','b'),{'pass1','pass2'})
        self.assertEqual(denied('a','acd'),set())
        self.assertEqual(control.scans,1)
        state.cities['d'].owner='a'
        self.assertEqual(denied('a','ac'),set())
        self.assertEqual(control.scans,2)
        del game._ai_routes
        self.assertEqual(denied('a','ac'),set())
        self.assertEqual(control.scans,3)

    def test_phase_shared_directed_cost_does_not_share_permissions_or_months(self):
        from remake import ai_core, route_hazards
        game,s = self.game,self.s
        with (game._strategy_routes(),
              patch.object(route_hazards, 'evaluate_leg', wraps=route_hazards.evaluate_leg) as price,
              patch.object(ai_core, 'invoke', wraps=ai_core.invoke) as native):
            def check_price(leg, calls):
                self.assertEqual(leg,route_hazards._python_evaluate_leg(game.catalog.data,*args,s.month))
                if ai_core.enabled():
                    self.assertEqual(native.call_count, calls)
                    self.assertEqual(native.call_args.args[0], 'restore_route_legs')
                    self.assertEqual(native.call_args.kwargs['checks'], [(0, r['from'], r['to'], s.month)])
                    price.assert_not_called()
                else:
                    self.assertEqual(price.call_count, calls)
                    native.assert_not_called()
            routes,_,first = game._python_route_graph(s)
            r = next(r for r in routes if not r.get('special') and not r.get('one_way'))
            other = next(t['id'] for t in routes if t is not r)
            args = r,r['from'],r['to']
            initial=first(*args)
            self.assertIsNotNone(initial[0])
            def graph(deny):
                return game._python_route_graph(s,denied=frozenset([deny]))
            filtered,_,second = graph(other)
            self.assertNotIn(other,[t['id'] for t in filtered])
            self.assertIn(r,filtered)
            self.assertEqual(initial,second(*args))
            check_price(initial[0], 1)
            s.month=s.month%12+1
            check_price(graph(other)[2](*args)[0], 2)


class PhysicalLegTests(TestCase):
    def test_native_physical_leg_prices_are_private_and_content_addressed(self):
        from test_remake_march_core import synthetic_config
        from remake import march_core as core
        from collections import OrderedDict
        data = synthetic_config()
        road = next(r for r in data['travel_routes'] if r['id'] == 's-a')

        def price():
            legs = core.invoke('restore_route_legs', data=data, routes=[road], checks=[(0, 's', 'a', 5)])
            return legs[0]

        with patch.object(core, '_leg_replies', OrderedDict()), core.using_backend('rust'), \
                patch.object(core, '_call_bytes', wraps=core._call_bytes) as native:
            leg = price()
            days = leg.pop('days')
            self.assertEqual(price()['days'], days)
            self.assertEqual(native.call_count, 1)
            road['days'] = days + 1
            self.assertNotEqual(price()['days'], days)
            self.assertEqual(native.call_count, 2)
            road['provenance'] = {'keep': ['live']}
            self.assertEqual(price()['provenance']['keep'], ['live'])
            self.assertEqual(native.call_count, 3)

    def test_worker_context_replacement_invalidates_even_same_numeric_handle(self):
        import json
        from collections import OrderedDict
        from remake import ai_core

        calls = []
        def worker(raw):
            request = json.loads(raw)
            if request['op'] == 'restore_route_legs':
                calls.append(request)
                return json.dumps(dict(ok=True, value=[dict(days=len(calls))]))
            return json.dumps(dict(ok=True, value=1))

        def leg(catalog, month=5):
            return ai_core.invoke('restore_route_legs', data=catalog,
                                  routes=catalog['travel_routes'], checks=[(0, 's', 't', month)])[0]

        with patch.multiple(ai_core, _web_call=None, _web_catalog=None, _web_context=None,
                            _web_legs=OrderedDict(), _web_route_indices={}):
            data = dict(travel_routes=[{}])
            ai_core.install_web(worker)
            first = leg(data)
            first.clear()
            self.assertEqual(leg(data)['days'], 1)
            self.assertEqual(leg(data, 6)['days'], 2)
            self.assertEqual(leg(dict(data))['days'], 3)
            ai_core.install_web(lambda raw: worker(raw))
            self.assertEqual(leg(data)['days'], 4)
            self.assertEqual(len(calls), 4)


class IslandTest(TestCase):
    @classmethod
    def setUpClass(cls):
        ReliefTests.setUpClass.__func__(cls)

    def setUp(self):
        ReliefTests.setUp(self)
        s, c = self.s, self.a
        c.gold = c.grain = 0
        grain_rotation.sync(s, c)
        self.store = industry.pool(s)['towns'][c.id]
        self.store['stock'] = {'tea': 1, 'silk': 1}
        self.store['exports'] = {'silk': dict(reserve=1, limit=1, profit=0, partner=None)}
        self.market = grain_market.row(s, c.id)
        self.reserve = self.market['monthly_supply']
        self.market['stock'] = self.reserve + 4
        self.now = grain_rotation.month(s)
        self.lots[c.id]['market'] = [[self.now-25, 2, self.reserve], [self.now-1, 2, 4]]
        self.row = self.rows[c.id]
        self.assertGreater(self.bills[c.id]['grain'], 4)

    def buy(self, danger=False):
        with patch.object(winter_supply, 'threatened', return_value={self.a.id} if danger else set()):
            local_finance.family_rations(self.game, self.s, self.rows, self.bills, [[self.a.id]], {})

    def test_no_spending_under_siege_or_against_food_market_reserve(self):
        self.buy(True)
        self.assertEqual(self.a.grain, 0)
        self.assertEqual(self.store['stock']['tea'], 1)
        self.buy()
        self.buy()
        self.assertEqual(self.market['stock'], self.reserve)
        self.assertEqual(self.store['stock'].get('tea', 0), 0)
        self.assertEqual(self.store['stock']['silk'], 1)
        self.assertEqual(self.lots[self.a.id]['lots'], [[self.now-1, 2, 4]])
        self.assertEqual(self.a.gold + self.row['flow']['payCost'], city_revenue.PRICES['tea'])
        self.assertEqual(self.row['flow']['payAid'], 0)
        paid = payroll.pay_city(self.s, self.a, {}, {})
        self.assertEqual(sum(r['grain_paid'] for r in paid.values()), 4)
        self.assertFalse(self.a.grain)

    def test_no_sale_for_old_lots_or_overpaid_stipend(self):
        self.lots[self.a.id]['market'][-1][0] = self.now-24
        self.buy()
        self.lots[self.a.id]['market'][-1][0] = self.now-23
        self.row['settlement']['covered'] = self.bills[self.a.id]['gold'] - 1
        self.buy()
        self.assertEqual(self.store['stock']['tea'], 1)
        self.assertEqual(self.row['flow']['payCost'], 0)
        self.assertEqual(self.a.grain, 0)

    def test_partial_purchase_respects_an_existing_wage_claim_and_transport(self):
        self.store['stock'] = {}
        self.bills[self.a.id]['gold'] = 100
        self.a.gold = 96
        self.buy()
        self.assertEqual(self.a.gold, 96)
        self.a.gold = 4
        with patch.object(fiscal, 'commitments', return_value=(3, 0)):
            self.buy()
            self.assertEqual(self.a.gold, 4)
        with patch.object(fiscal, 'commitments', return_value=(0, 0)):
            self.buy()
        self.assertEqual(self.a.grain, 4)
        self.assertGreaterEqual(self.a.gold, 2)
        self.assertEqual(4 - self.a.gold, self.row['flow']['payCost'])


class NewDistrictTests(TestCase):
    def test_both_dated_districts_have_a_survey_and_an_entry_from_parent(self):
        from types import SimpleNamespace
        from remake import battle_survey
        for date, cities in battle_survey.atlas()['dates'].items():
            year, month = divmod(int(date), 100)
            catalog = SimpleNamespace(data=dict(start_year=year, start_month=month))
            for key, first, parent in (('piling', 234, 'wujun'), ('xiangcheng', 264, 'yingchuan')):
                with self.subTest(date=date, city=key):
                    self.assertEqual(key in cities, year >= first)
                    # Older openings can continue past the founding date.
                    field = battle_survey.field(battle_survey.identity(catalog, key))
                    self.assertEqual(list(map(len, field['classes'])), [31] * 19)
                    self.assertIn(parent, field['entries'])

    def test_nearest_surplus_is_used_before_large_distant_city(self):
        from types import SimpleNamespace
        from remake import opening_reserves
        links = {'a': {'b'}, 'b': {'a', 'c'}, 'c': {'b'}}
        state = SimpleNamespace(cities={k: SimpleNamespace(gold=g) for k, g in zip(links, (10, 90, 500))})
        needs = dict(a=100, b=0, c=0)
        margins = dict(a=0, b=60, c=200)
        opening_reserves._distribute(state, links, 'gold', margins, needs, links)
        self.assertEqual([c.gold for c in state.cities.values()], [110, 30, 460])
        self.assertEqual(margins, dict(a=0, b=0, c=160))
        self.assertFalse(any(needs.values()))

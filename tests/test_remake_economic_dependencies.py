"""Economic reuse within one strategic AI phase, compared with uncached planning."""
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))

from remake import faction_economy as economy, grain_market, grain_units, market_pricing
from remake import granary_demand, logistics, transport_candidates, transport_coordination as coordination
from remake import transport_infrastructure as wharf, winter_agriculture
from remake.campaign import Campaign, Catalog
from remake.transport_offer_cache import CityOfferCache


class PlanningTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT/'game/data/campaigns/208-10.json')

    def setUp(self):
        game = self.game = Campaign(self.catalog, record_journal=False)
        game.command('new', dict(faction='observer',seed=2026,lifespan='none',
                     weather_rules_version=23, weather_forecast_version=231,
                     regional_market_rules_version=301, strategic_granary_rules_version=3021,
                     transport_capacity_rules_version=303, transport_coordination_rules_version=30412), 0)
        self.state = game.state
        self.state.phase = 'ai'
        self.enterContext(grain_units.using(self.state))
        self.enterContext(game._strategy_routes())
        self.city = max((c for c in self.state.cities.values() if c.owner=='wei'),
                        key=lambda c: len(c.roster.officer_ids))

    def plan(self, **kw):
        return economy.plan(self.game, self.state, 'wei', coordinated=True, granary=True, **kw)

    def fresh(self, **kw):
        with patch.object(self.game, '_ai_routes', None):
            return self.plan(**kw)

    def check(self, expected, **kw):
        with patch.object(economy,'capacity', wraps=economy.capacity) as visits:
            actual = self.plan(**kw)
        self.assertCountEqual([call.args[2].id for call in visits.call_args_list], expected)
        reference = self.fresh(**{k:v for k,v in kw.items() if not k.endswith('_memo')})
        self.assertEqual(repr(actual),repr(reference))
        return actual

    def test_phase_prices_are_borrowed_until_enrichment_and_results_are_private(self):
        from remake import military_budget
        budgets = military_budget.budgets
        borrowed = {}
        def observe(*args, **kw):
            rows = budgets(*args, **kw)
            prices = kw['memo'] if kw['memo'] is not None else kw['dependencies'].prices
            for key, row in rows.items():
                self.assertIs(row, prices[key][1])
            borrowed.update(rows)
            return rows
        reference = repr(self.fresh())
        scheduler = dict(economy_memo={}, budget_memo={}, forecast_memo={})
        with patch.object(military_budget, 'budgets', side_effect=observe):
            for options in ({}, scheduler, scheduler, {}):
                plan = self.plan(**options)
                self.assertEqual(repr(plan), reference)
                self.assertEqual(borrowed.keys(), plan.budgets.keys())
                for key, row in plan.budgets.items():
                    self.assertIsNot(row, borrowed[key])
                    self.assertNotIn('minimum_reserve', borrowed[key])
                    row.clear()
                for forecast in plan.cities.values():
                    forecast.gaps.clear()
                    forecast.balances.clear()
                    forecast.convoy_receipts.append({'id': 1})
                    for values in (forecast.risky_receipts, forecast.conditional_receipts,
                                   forecast.receipts, forecast.wharf_receipts):
                        values[1] = -1
        self.check([])

    def test_one_projection_per_plan_and_current_escort_and_march_rosters(self):
        game, state, source = self.game, self.state, self.city.id
        target = next(k for k in self.plan().cities if k != source)
        first, second = self.city.roster.officer_ids[:2]
        state.officers[first].troops = 311
        state.officers[second].troops = 223
        convoys = state.extension['logistics']['convoys']
        marches = state.extension['travel']['marches']
        convoys.append(dict(owner='wei', id=1001, source=source, target=target, officers=[first],
                            delivery_done=False, status='outbound', target_march=None,
                            cargo=dict(grain=200), journeys=[dict(arrival_turn=state.turn+1,
                                                                 supply=dict(remaining=17))]))
        def read():
            return economy.plan(game, state, 'wei', coordinated=True)
        def check(away, net):
            with patch.object(logistics, 'planning_inbound', return_value=net) as inbound, \
                 patch.object(granary_demand, 'inbound', return_value=dict(status='reliable', net=net, eta=1)):
                result = read()
                self.assertEqual(inbound.call_count, len(convoys))
                self.assertEqual(result.active_away, away)
                self.assertEqual(result.budgets[target]['inbound'], net)
                with patch.object(game, '_ai_routes', None):
                    self.assertEqual(repr(read()), repr(result))
        check(311, 200)
        marches.append(dict(owner='wei', kind='transfer', officers=[second], source=source,
                            target=target, supply=dict(remaining=91)))
        check(534, 139)
        convoys.pop()
        check(223, 0)
        marches.pop()
        check(0, 0)

    def test_cash_market_development_and_staff_changes_only_reprice_the_affected_city(self):
        state,city = self.state,self.city
        key = city.id
        first = self.plan()
        self.assertGreater(len(first.cities),2)
        first.cities[key].balances.clear()
        first.cities[key].receipts.clear()
        first.cities[key].gaps.clear()
        first.budgets[key]['stock'] = -1
        self.check([])
        city.gold += 1
        self.check([key])
        city.grain += 50
        self.check([key])
        city.reserves += 100
        self.check([key])
        grain_market.row(state,key)['stock'] = 0
        self.assertEqual(self.check([key]).budgets[key]['market_affordable'],0)
        market_pricing.pool(state)['snapshots'][key][0] += 1
        self.check([key])
        state.extension['domestic']['cities'][key].update(
            income_month=state.year*12+state.month-1, income_rate_units=10000)
        self.check([key])
        state.extension['city_development']['cities'][key]['population'] += 2000
        self.check([key])
        state.extension['facilities']['cities'][key]['damage'] += 1
        self.check([key])
        ruler = state.extension['leaders']['wei']
        person = next(i for i in city.roster.officer_ids if type(i) is int and i!=ruler)
        officer = state.officers[person]
        officer.experience = 0 if officer.experience>=49000 else 49000
        self.check([key])
        other = next(c for c in state.cities.values() if c.owner=='wei' and c is not city)
        city.roster.officer_ids.remove(person)
        other.roster.officer_ids.append(person)
        self.check([key,other.id])

    def test_calendar_horizon_and_agricultural_risk_change_before_reuse(self):
        game,state = self.game,self.state
        keys = list(self.plan().cities)
        self.check([])
        state.day = 21
        self.check(keys)
        self.check(keys, turns=6)
        self.check([], turns=6)
        state.month = 5
        self.check(keys)
        region = winter_agriculture.region_for(game,self.city.id)
        original = winter_agriculture.multiplier
        def revised(current, where, date):
            return 65 if where==region and date[1]==6 else original(current, where, date)
        changed = [k for k in keys if winter_agriculture.region_for(game,k)==region]
        with patch.object(winter_agriculture,'multiplier',side_effect=revised):
            self.check(changed)
            self.check([])
        self.check(changed)
        with patch.object(winter_agriculture,'planning_enabled',return_value=True), \
             patch.object(winter_agriculture,'planning_multiplier',
                          side_effect=lambda s,r,date: 30 if r==region else 100):
            self.check(changed)
        self.check(changed)

    def test_holds_and_pre_meal_receipts_refresh_independently_of_base_prices(self):
        state,city = self.state,self.city
        key = city.id
        city.grain = 5000
        all_keys = list(self.plan().cities)
        book = economy.Commitments()
        item = economy.Commitment('march:19:1', 'wei', key, key, 320, 3, state.turn, state.turn+1)
        self.assertTrue(book.reserve(item,city.grain))
        with patch.object(economy, 'pending', return_value=book):
            # The first staging hold adds a field to every budget.
            reserved = self.check(all_keys)
            self.assertEqual(reserved.budgets[key]['reserved_grain'],320)
            self.assertEqual(reserved.budgets[key]['staging_grain'],320)
            book.release(item)
            self.check(all_keys)
        state.extension[wharf.FIELD] = wharf.COORDINATED_VERSION
        inbound = {key:{1:350}}
        with patch.object(wharf,'planned_receipts',side_effect=lambda *args:{key:inbound[key].copy()}):
            actual = self.check([key])
            self.assertEqual(actual.cities[key].wharf_receipts,{1:350})
            inbound[key] = {2:350}
            self.check([key]).cities[key].wharf_receipts.clear()
            self.check([])

    def test_recovery_reads_the_current_price_and_drops_stale_endpoints(self):
        city = self.city
        original = self.plan()
        target = next(k for k in original.cities if k!=city.id)
        cache = CityOfferCache()
        args = dict(budget_memo=cache.budgets,roster_memo=cache.roster_totals,
                    economy_memo=cache.economy_rows,forecast_memo={})
        self.check([],**args)
        from test_remake_transport_coordination import offer, Demand
        order = offer(Demand('wei','city',target,1,100,200,200),source=city.id,channel='regional')
        city.grain -= 101
        self.state.cities[target].grain += 95
        cache.after_order(order, True)
        self.check([city.id,target],**args)
        self.check([])
        def partial_purchase(*args):
            city.gold -= 9
            city.grain += 1000
            return None,0,1000
        with patch.object(transport_candidates,'commit',side_effect=partial_purchase):
            success,_,reason = coordination._commit(self.game,self.state,order)
        self.assertFalse(success)
        self.assertEqual(reason,'purchased_grain_retained')
        cache.after_order(order, False)
        self.assertNotIn('priced_city_rows',self.game._ai_routes[1])
        self.check(list(original.cities), **args)

    def test_external_inputs_and_phase_exit_do_not_contaminate_the_saved_prices(self):
        game,state = self.game,self.state
        first = self.plan()
        expected = list(first.cities)
        self.check(expected, stationed={key:0 for key in expected})
        self.check([])
        other = Campaign(self.catalog, record_journal=False)
        with self.assertRaisesRegex(RuntimeError,'aborted'):
            with other._strategy_routes():
                economy.plan(other,state,'wei')
                self.assertIn('priced_city_rows',other._ai_routes[1])
                raise RuntimeError('aborted')
        self.assertFalse(hasattr(other,'_ai_routes'))
        with other._strategy_routes():
            self.assertNotIn('priced_city_rows',other._ai_routes[1])
        self.check([])

    def test_convoy_risk_changes_despite_unchanged_quoted_amount(self):
        state = self.state
        source = self.city.id
        key = next(k for k in self.plan().cities if k!=source)
        convoy = dict(owner='wei', id=1001, source=source, target=key, officers=[], delivery_done=False,
                      status='outbound', target_march=None, cargo=dict(grain=200),
                      journeys=[dict(arrival_turn=state.turn+1,supply=dict(remaining=17))])
        state.extension['logistics']['convoys'].append(convoy)
        fact = dict(status='reliable', net=200, eta=1)
        with patch.object(logistics,'planning_inbound',return_value=200), \
             patch.object(granary_demand,'inbound',side_effect=lambda *args:fact.copy()):
            self.assertEqual(self.check([source,key]).budgets[key]['inbound'],200)
            fact.update(status='seasonal',conditional_eta=2)
            self.assertEqual(self.check([key]).budgets[key]['inbound'],0)
            fact.update(conditional_eta=4)
            result = self.check([]).cities[key]
            self.assertEqual(result.conditional_receipts,{4:200})
            result.convoy_receipts.clear()
            fact.update(status='blocked')
            self.assertEqual(self.check([]).cities[key].convoy_receipts,[fact])
            convoy['status'] = 'returning'
            self.assertFalse(self.check([key]).cities[key].convoy_receipts)

    def test_recovery_after_a_real_dispatch_matches_unbatched_fresh_search(self):
        from remake import command_books, grain_dispatch, granary_planning, regional_procurement
        from remake import supply_batch, winter_weather
        from remake.transport_demands import Demand

        game, state = self.game, self.state
        state.month = 7
        state.extension['strategic_granary']['features']['proactive'] = True
        weather = state.extension[winter_weather.POOL]
        for region in weather['regions'].values():
            region.update(depth=0, severity=0)
        for ice in weather['ice'].values():
            ice.update(index=0, state=0)
        keys = [city.id for city in state.cities.values() if city.owner=='wei']
        for key in keys:
            state.cities[key].grain = 0 if key in keys[:3] else 65000
            state.extension['logistics']['cities'][key]['policy'].update(
                enabled=True, max_grain=15000, max_officers=1)
            grain_market.row(state,key)['stock'] = 20000
        needs = [Demand('wei','city',k,1,100,2400,2400,
                        channels=('local','ordinary','granary','regional')) for k in keys[:3]]

        def comparison():
            op = transport_candidates.Pass(game, state, 'wei', efficient=False,
                                           features=state.extension[coordination.POOL]['features'])
            op.city_offers = CityOfferCache()
            return op

        op, previous = comparison(), comparison()
        windows = op.city_offers
        args = dict(budget_memo=windows.budgets, roster_memo=windows.roster_totals,
                    economy_memo=windows.economy_rows, forecast_memo={})

        def compare(expected):
            before = game.to_dict()
            plan = self.check(expected,**args)
            with (patch.object(supply_batch,'RouteBatch',wraps=supply_batch.RouteBatch) as batches,
                  patch.object(grain_dispatch, '_donors', wraps=grain_dispatch._donors) as donors,
                  patch.object(granary_planning.Network, '_donor', autospec=True,
                               side_effect=granary_planning.Network._donor) as depots,
                  patch.object(regional_procurement.Planner, '_source_offer', autospec=True,
                               side_effect=regional_procurement.Planner._source_offer) as markets):
                selected = op.build(needs,plan,None,None,set())
            # The first read examines all cities. After a real dispatch
            # exactly the two endpoints need a new source classification.
            changed = expected or keys
            self.assertCountEqual([key for call in donors.call_args_list for key in call.kwargs['sources']], changed)
            self.assertCountEqual([call.args[1] for call in depots.call_args_list], changed)
            self.assertCountEqual([call.args[1].id for call in markets.call_args_list], changed)
            reference = comparison()
            with patch.object(game,'_ai_routes',None), patch.object(supply_batch,'RouteBatch',return_value=None):
                fresh = reference.build(needs,self.plan(),None,None,set())
            self.assertEqual(selected,fresh)
            self.assertEqual(op.failures,reference.failures)
            # Already priced lanes precede new lanes in the failure ledger.
            # Keep that page history when comparing the exact reason order.
            previous.city_offers.sources = None
            self.assertEqual(previous.build(needs,plan,None,None,set()), selected)
            self.assertEqual([(k,list(v.items())) for k,v in op.failures.items()],
                             [(k,list(v.items())) for k,v in previous.failures.items()])
            self.assertEqual(windows.lanes,reference.city_offers.lanes)
            self.assertEqual(game.to_dict(),before)
            return batches.call_count

        self.plan()  # A direct economic read before entering the scheduler.
        self.assertGreater(compare([]),0)
        row = next(item for _,_,offers,_ in windows.lanes.values()
                   for item in offers if item.channel=='ordinary')
        old_sources = op.sources
        stock = state.cities[row.source].grain
        books = command_books.remaining(state,'wei')
        success, spent, reason = coordination._commit(game,state,row)
        self.assertTrue(success and spent,reason)
        self.assertEqual(books-command_books.remaining(state,'wei'),row.command_books)
        self.assertLess(state.cities[row.source].grain,stock)
        windows.after_order(row,success)
        previous.city_offers.after_order(row,success)
        previous.next_plan()
        op.next_plan()
        compare([row.source,row.target])
        self.assertIsNot(old_sources,op.sources)
        self.assertFalse(any(row.escorts[0] in o.escorts for _,_,offers,_ in windows.lanes.values()
                             for o in offers))
        self.check([])

    def test_only_known_city_orders_carry_unaffected_sources_to_the_next_plan(self):
        from types import SimpleNamespace
        from remake import strategic_granary, supply_sources

        state = self.state
        plan = self.plan()
        a,b,c,d,untouched = list(plan.budgets)[:5]
        order = SimpleNamespace(channel='ordinary',source=a,target=b)
        book = CityOfferCache()

        def refresh():
            book.refresh(state, 'wei', plan)
            return supply_sources.SupplySources(self.game, state, 'wei', cache=book).rows

        rows = refresh()
        for key in plan.budgets:
            rows.ordinary[key] = key
            for mode in (False, True):
                rows.granary[key,0,mode] = key
                rows.regional[key,'procurement',mode,True] = key
            for other in plan.budgets:
                book.lanes[key,other] = (key,other)
        prior = dict(book.lanes)
        book.after_order(order, True)
        # A new granary hold can invalidate a different pair on this turn.
        hold = dict(id=7,owner='wei',source=c,target=d,load=60,rations=2)
        with patch.object(strategic_granary,'commitments',return_value=[hold]):
            self.assertIs(refresh(), rows)
        changed = {a,b,c,d}
        self.assertEqual(book.lanes, {k:v for k,v in prior.items() if changed.isdisjoint(k)})
        self.assertEqual(set(rows.ordinary),set(plan.budgets)-changed)
        for values in (rows.granary,rows.regional):
            self.assertCountEqual(values.values(), list(rows.ordinary)*2)

        for channel in ('ordinary','granary','regional','local'):
            order.channel = channel
            rows.ordinary[untouched] = untouched
            book.after_order(order, True)
            self.assertIs(refresh(), rows)
            self.assertIn(untouched, rows.ordinary)

        for channel,success in [('regional',False), ('army',True), ('convoy',True), ('transshipment',True)]:
            order.channel = channel
            book.after_order(order, success)
            self.assertIsNone(book.sources)
            fresh = refresh()
            self.assertIsNot(fresh, rows)
            self.assertEqual(fresh.ordinary,{})
            rows = fresh
        self.assertIsNot(refresh(), rows)

    def test_appointment_change_invalidates_both_sources_and_cached_lanes(self):
        from remake import domestic, supply_sources
        from types import SimpleNamespace
        book = CityOfferCache()
        plan = self.plan()
        a,b,c,d = list(plan.budgets)[:4]
        book.refresh(self.state, 'wei', plan)
        original = supply_sources.SupplySources(self.game,self.state,'wei',cache=book)
        book.lanes[c,d] = 'stale'
        original.rows.ordinary[c] = 'stale'
        book.after_order(SimpleNamespace(channel='local',source=a,target=a), True)
        book.refresh(self.state, 'wei', plan)
        assigned = dict(original.posts, civil='new-civil-officer')
        with patch.object(domestic, 'appointments',return_value=assigned):
            new = supply_sources.SupplySources(self.game,self.state,'wei',cache=book)
        self.assertIsNot(original.rows,new.rows)
        self.assertEqual(new.rows.ordinary,{})
        self.assertEqual(book.lanes,{})

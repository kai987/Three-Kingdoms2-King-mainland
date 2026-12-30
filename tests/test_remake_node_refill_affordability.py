"""Keep real current-weather funds aligned with the independent node rule."""
from dataclasses import asdict, replace
from contextlib import contextmanager
from campaign_fixtures import archived_staff_opening
import node_refill_affordability_fixture as fixture
import unittest
from unittest.mock import patch

from node_refill_affordability_fixture import (FAR, RELAY, SOURCE, STATE_546, STATE_566, TARGET, advance, arm, opening, preview, primary,
                                               provisioned, record_boundary, route, run_action, session_for, signature,
                                               source_ids, supply_numbers, transfer)
from remake import (army_ration_budget, city_economy, grain_units, historical_campaigns, logistics_strategy,
                    march_supply, node_refill, staging_supply, winter_travel)
from remake.strategic_ai import StrategicAI
from remake import facilities, officers, scholarship, treasures
from remake.campaign import digest


@contextmanager
def historical_opening():
    """Keep the signed 5.46–5.67 capacity and clerk inputs only for the old hashes."""
    current = fixture.cold_catalog
    supply = fixture.resupply_catalog

    def stored():
        catalog = supply()
        catalog.data['rules']['city_officer_capacity'] = 99
        return catalog

    def previous(**kwargs):
        catalog = current(**kwargs)
        catalog.rules = replace(catalog.rules, city_officer_capacity=99)
        catalog.data['rules']['city_officer_capacity'] = 99
        return catalog

    with (archived_staff_opening(), patch.object(fixture, 'resupply_catalog', stored),
          patch.object(fixture, 'cold_catalog', previous)):
        yield


def signed_state(game):
    """These three historical fixtures predate the household waiting register."""
    state = game.to_dict()
    if state['extension'].pop('women_debut') != {}:
        raise AssertionError('Unexpected change to the historical household roster')
    return state


class NodeRefillAffordability(unittest.TestCase):
    @historical_opening()
    def test_previous_cold_opening_preserves_the_original_digest(self):
        # Replay the 5.46 rules only for this old input. The actual four
        # combinations below use the current ratings and treasury.
        governor = treasures._governor

        def prior_governor(*args, **kwargs):
            kwargs['previous'] = True
            return governor(*args, **kwargs)

        with (patch.object(facilities, 'SCHEMA', scholarship.LEGACY),
              patch.object(officers, 'ADJUSTMENTS', {}),
              patch.object(treasures, 'SCHEMA', treasures.PREVIOUS_SCHEMA),
              patch.object(treasures, '_governor', prior_governor)):
            self.assertEqual(digest(signed_state(opening())), STATE_546)

    @historical_opening()
    def test_cold_opening_only_changes_facility_schema_since_566(self):
        with patch.object(facilities, 'SCHEMA', scholarship.LEGACY):
            old = signed_state(opening())
        self.assertEqual(digest(old), STATE_566)
        old['extension']['facilities']['schema'] = scholarship.CURRENT
        self.assertEqual(signed_state(opening()), old)

    def test_formal_preview_and_actual_cold_node_four_combinations(self):
        with historical_opening():
            legacy = opening()
            self.assertEqual(legacy.catalog.sha256, fixture.CATALOG_567)
            self.assertEqual(digest(signed_state(legacy)), fixture.STATE_567)
        data = primary(expect=(True,False,True,False))
        arm_with_node = data['arms'][1]
        self.assertEqual(arm_with_node['query_counts'],dict(weights=[[0,10],[10,30]],absent=1))

    def test_cold_source_and_single_relay_thresholds(self):
        game = arm(opening(),0,3062)
        quote = route(game)
        state = game.state
        source, relay = state.cities[SOURCE], state.cities[RELAY]
        for first, free, expected in ((108,215,False),(108,216,True),(107,216,False)):
            source.grain, relay.grain = first, 320+free
            game.validate(state)
            before = signature(game)
            with (patch.object(city_economy,'absent_troops',wraps=city_economy.absent_troops) as absent,
                  patch.object(winter_travel,'ration_weight',wraps=winter_travel.ration_weight) as weights):
                actual = provisioned(game,quote)
            self.assertIs(actual,expected)
            self.assertEqual((absent.call_count,weights.call_count),(int(first>=108),2 if first>=108 else 1))
            self.assertEqual(signature(game),before)
            record_boundary('source_and_relay_boundary',game,initial_stock=first,relay_free=free,feasible=actual)

    def test_two_relays_carry_credit_and_previews_remain_conditional(self):
        game = arm(opening(through=True),0,3062)
        state = game.state
        source, one, two = (state.cities[city] for city in (SOURCE,RELAY,TARGET))
        source.grain, one.grain, two.grain = 108, 320+216, 320+214
        quote = route(game,FAR)
        self.assertEqual(quote['path'],[SOURCE,RELAY,TARGET,FAR])
        self.assertEqual([leg['days'] for leg in quote['routes']],[10,20,20])
        self.assertFalse(provisioned(game,quote))
        two.grain += 1  # The extra 3,000,000 credit makes 215 sufficient, rather than 216.
        game.validate(state)
        before = signature(game)
        with (patch.object(winter_travel,'ration_weight',wraps=winter_travel.ration_weight) as weights,
              patch.object(city_economy,'absent_troops',wraps=city_economy.absent_troops) as absent,
              patch.object(city_economy,'town_level',wraps=city_economy.town_level) as town):
            self.assertTrue(provisioned(game,quote))
        self.assertEqual(signature(game),before)
        q = winter_travel.QUANTA
        intervals = [[c.kwargs['position']//q,c.kwargs['stop']//q] for c in weights.call_args_list]
        self.assertEqual(intervals,[[0,10],[10,30],[30,50]])
        self.assertEqual(absent.call_count,1)
        towns = [c.args[2] for c in town.call_args_list]
        self.assertEqual(towns,[RELAY,TARGET])
        record_boundary('two_relays',game,below_boundary=False,at_boundary=True,intervals=intervals,
                        absent_scans=absent.call_count,city_meals=towns,credits=[1_000_000,3_000_000,0])
        one.grain -= 1
        with patch.object(winter_travel,'ration_weight',wraps=winter_travel.ration_weight) as early:
            self.assertFalse(provisioned(game,quote))
        self.assertEqual(early.call_count,2)
        session = session_for(game)
        rows = preview(session,source_ids(game),FAR)['primary']['logistics']['refills']
        expected = [(RELAY,215,216,1,False),(TARGET,215,215,0,True)]
        self.assertEqual([(r['city'],r['stock'],r['required'],r['shortfall'],r['conditional']) for r in rows],expected)
        record_boundary('conditional_preview',game,refills=rows,ai_intervals_before_decline=early.call_count)

    def test_neutral_passage_groups_the_current_weather_interval(self):
        game = arm(opening(through=True,rounding_variant=True,passage_owner='neutral'),0,3062)
        state = game.state
        city = state.cities[TARGET]
        self.assertEqual(city.roster.officer_ids,[])
        self.assertEqual(city.owner,'neutral')
        city.grain = 20_000
        state.cities[RELAY].grain = 320+391
        state.cities[FAR].grain = 0  # A physical destination need not provide outbound grain.
        game.validate(state)
        self.assertTrue(historical_campaigns.transit_allowed(state,'shu',city.owner))
        quote = route(game,FAR)
        self.assertEqual(quote['path'],[SOURCE,RELAY,TARGET,FAR])
        self.assertEqual([leg['days'] for leg in quote['routes']],[10,18,18])
        q = winter_travel.QUANTA
        with grain_units.using(state):
            combined = march_supply.quoted_weight(game,state,quote,36,offset=10)
            split = winter_travel.checkpoint_forecast(game,state,quote,position=10*q,stop=46*q)[1]
        # 50.4 travel days at 137,500 plus 0.6 daily rest at 100,000.
        self.assertEqual((combined,split),(6_990_000,7_090_000))
        self.assertFalse(provisioned(game,quote))  # Sky-high neutral storage cannot close the gap.
        state.cities[RELAY].grain += 1  # (280*6,990,000 - 1,000,000) rounded up in units of 5,000,000.
        with patch.object(city_economy,'town_level',wraps=city_economy.town_level) as meals:
            self.assertTrue(provisioned(game,quote))
        self.assertEqual([call.args[2] for call in meals.call_args_list],[RELAY])
        stop, = preview(session_for(game),source_ids(game),FAR)['primary']['logistics']['refills']
        self.assertEqual((stop['city'],stop['next'],stop['stock'],stop['required']),(RELAY,FAR,392,392))
        record_boundary('neutral_passage',game,grouped_weight=combined,physical_checkpoint_weight=split,
                        neutral_stock=city.grain,refill=stop)

    def test_old_paths_including_reachable_306_fallback_and_staging(self):
        cold = arm(opening(through=True),306,3062)
        quote = route(cold,FAR)
        with patch.object(StrategicAI,'_provisioned_in_current_weather',side_effect=AssertionError('wrong branch')):
            self.assertFalse(provisioned(cold,quote))
            # Use the same roads with an independently valid opening where the empty
            # passage belongs to Wei. The prior legal quote now has a blocked leg.
            blocked = arm(opening(through=True,passage_owner='wei'),306,3062)
            state = blocked.state
            self.assertEqual(state.cities[TARGET].owner,'wei')
            self.assertIsNone(route(blocked,FAR))
            with grain_units.using(state):
                plan = army_ration_budget.plan(blocked,state,quote,'shu',280,5_000_000,lambda k:state.cities[k].grain)
            self.assertIsNone(plan)  # The once-legal route lost access to an intermediate node.
            self.assertFalse(provisioned(blocked,quote))
            state.cities[RELAY].grain = 320+242  # Old static bill for the two remaining legs together.
            answer = provisioned(blocked,quote)
            self.assertTrue(answer)  # Existing static fallback for an already supplied quote.
            record_boundary('306_existing_fallback',blocked,stale_path=quote['path'],fresh=None,plan=None,
                            ai_checked=[False,answer],free_checked=[140,242])

            warm = opening(weather=0)
            explicit = opening(weather=0,extra={node_refill.FIELD:0,army_ration_budget.FIELD:0})
            self.assertEqual(warm.to_dict(),explicit.to_dict())
            self.assertNotIn(node_refill.FIELD,explicit.state.extension)
            self.assertNotIn(army_ration_budget.FIELD,explicit.state.extension)
            no_weather = arm(warm,0,3062)
            self.assertFalse(node_refill.supported(no_weather.state))
            self.assertTrue(provisioned(no_weather,route(no_weather)))
            single = arm(opening(),0,3062)
            single.state.cities[RELAY].grain = 0
            self.assertTrue(provisioned(single,route(single,RELAY)))
            with logistics_strategy.experiment(4,army=True,recovery=True,
                                               candidate=dict(occupation=True,after_six=60,no_source=55)):
                staged = arm(opening(),0,3062)
                s = staged.state
                self.assertTrue(logistics_strategy.staging(s))
                with patch.object(staging_supply,'assess',wraps=staging_supply.assess) as assess:
                    staged_answer = provisioned(staged,route(staged))
                self.assertEqual(assess.call_count,1)
                record_boundary('staging_guard',staged,provisioned=staged_answer,staging_assess_calls=assess.call_count)

    def test_live_cash_and_fractional_credit_pay_existing_stop_meal(self):
        game = arm(opening(),0,3062)
        game.state.cities[RELAY].grain = 466
        unit = transfer(game,SOURCE,TARGET,source_ids(game))
        advance(game,unit,24)
        state, book = game.state, unit['supply']
        source = state.cities[RELAY]
        self.assertEqual(march_supply.current_city(unit),RELAY)
        self.assertEqual((book['consumed'],book['remaining'],book['credit_units']),(108,0,1_000_000))

        def receive_grain():
            # Seed legal carried food with both the warehouse debit and actual ration receipt.
            source.grain -= march_supply.receive(book,6,'city',source.id,state.turn)

        run_action(game,'city_to_bag_fixture_debit',dict(stock=466,quantity=6,tick=24),receive_grain)
        self.assertEqual((source.grain,book['received'],book['remaining'],book['credit_units']),(460,6,6,1_000_000))
        opening_book = supply_numbers(book)
        position = winter_travel.work(book)
        with patch.object(node_refill,'pickup',wraps=node_refill.pickup) as pickup:
            day, = advance(game,unit,25)
        self.assertEqual(pickup.call_args.args[:3],(140,210,0))
        self.assertEqual((day['paid_grain'],day['missing_grain'],day['refill']['actual_received_grain']),(6,0,0))
        self.assertEqual((source.grain,book['remaining'],book['credit_units'],winter_travel.work(book)),
                         (460,0,3_000_000,position))
        self.assertEqual(book['loaded']+book['received'],book['consumed']+book['remaining'])
        record_boundary('real_bag_and_credit',game,before=opening_book,after=supply_numbers(book),actual=day)

    def test_population_and_live_departure_refresh_city_meal_and_free_stock(self):
        game = arm(opening(),0,3062)
        state = game.state
        city = state.cities[FAR]
        city.grain = 1000

        def allowance(g):
            with grain_units.using(g.state):
                return node_refill.Protection(g,g.state).allowance(g.state.cities[FAR])

        original = allowance(game)
        # Town 1 residents pay 360/month and 800 stationed troops pay 144/month.
        self.assertEqual((original.meal.population,original.meal.active,original.meal.reserves,
                          original.meal.town,original.meal.grain,original.free),(20000,800,0,1,168,832))
        state.extension['city_development']['cities'][FAR]['population'] = 20_900
        game.validate(state)
        updated = allowance(game)
        self.assertEqual((updated.meal.grain,updated.free),(174,826))  # 377+144; second installment.
        officer = city.roster.officer_ids[1]
        self.assertEqual(state.officers[officer].troops,560)
        transfer(game,FAR,RELAY,[officer])
        city = game.state.cities[FAR]
        self.assertIn(officer,city.roster.officer_ids)
        now = allowance(game)
        self.assertEqual((now.meal.population,now.meal.active,now.meal.reserves),(20900,240,0))
        self.assertEqual((now.meal.grain,now.free),(140,city.grain-140))  # 377+44; 560 now marching.
        self.assertEqual(now,allowance(game))
        record_boundary('population_and_garrison',game,original=asdict(original),population=asdict(updated),
                        departed=asdict(now),post_departure_stock=city.grain,officer=officer)


if __name__=='__main__':
    unittest.main()

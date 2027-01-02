"""Shared resource allocation, dated receipts, and campaign round trips."""
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from random import Random
import sys
from unittest import TestCase
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))

from remake import army_relief, city_economy, command_books, domestic, faction_economy, grain_dispatch, grain_units, logistics
from remake import logistics_strategy, march_supply, staging_supply
from remake import logistics_rules
from remake import regional_market, transport_candidates, transport_coordination as coordination
from remake.campaign import Campaign, Catalog, verified_save_content
from remake.errors import GameError
from remake.march_core import backend_status, using_backend
from remake.transport_allocation import Candidate, compatible, select
from remake.transport_demands import Demand, city_shortage


class Headless(Campaign):
    def view(self):
        return {}


def offer(demand, source='a', officer=1, *, channel='ordinary', books=1, net=500, tick=10):
    return Candidate(demand, channel, source, str(demand.target), (officer,), 'land', tick, tick,
                     net, net, net, 20, 10, 10, books, {})


class CoordinationTests(TestCase):
    def test_generation_prices_overlapping_donor_pages_once_until_an_order(self):
        from remake import supply_sources
        game = self.recovery(capacity=True)
        state = game.state
        state.phase = 'ai'
        op = transport_candidates.Pass(game, state, 'wei', efficient=True)
        keys = [k for k,c in state.cities.items() if c.owner=='wei']
        for key in keys:
            state.cities[key].grain = 65000
            state.extension['logistics']['cities'][key]['policy'].update(
                enabled=True, max_grain=15000, max_officers=1)

        for _ in range(2):
            op.next_plan()
            op.sources = supply_sources.SupplySources(game, state, 'wei')
            plan = faction_economy.plan(game, state, 'wei', coordinated=True)
            by_policy, blocked = grain_dispatch._donors(game, state, plan, coordinated=True, reserve=True)
            with patch.object(grain_dispatch, '_donors', wraps=grain_dispatch._donors) as price:
                seen = set()
                for pages in (keys[2:5], keys[:4], keys[:4], keys[-2:], keys):
                    subset = frozenset(pages)
                    ready, reasons = op._ordinary_sources(plan, subset, True)
                    self.assertEqual({k:v for k,v in ready.items() if v},
                        {k:rows for k,v in by_policy.items() if (rows := [r for r in v if r[0] in subset])})
                    self.assertEqual(list(reasons.items()), [(k,v) for k,v in blocked.items() if k in subset])
                    seen.update(pages)
                    checked = [k for call in price.call_args_list for k in call.kwargs['sources']]
                    self.assertCountEqual(checked, seen)
            for key in keys:
                state.cities[key].grain = 0
                for ident in state.cities[key].roster.officer_ids:
                    state.extension['officer_actions'][str(ident)] = state.turn

    def test_generation_deadline_cache_resets_for_revised_installments(self):
        game = self.recovery()
        op = transport_candidates.Pass(game, game.state, 'wei', efficient=True)
        first = Demand('wei', 'city', 'test', 1, 30, 300, 300, installments=((10, 100), (30, 200)))
        later = replace(first, installments=((10, 200), (30, 100)))
        with patch.object(Demand, 'after', autospec=True, side_effect=Demand.after) as due:
            self.assertEqual([op._needed(first, tick) for tick in (9, 10, 10, 10, 30)], [300,200,200,200,0])
            self.assertEqual(due.call_count,3)
            self.assertEqual(op._needed(later, 10),100)
            self.assertEqual(due.call_count,4)
            op.next_plan()
            self.assertEqual(op._needed(later,10),100)
            self.assertEqual(due.call_count,5)

    def test_generation_rejects_empty_load_but_keeps_return_priority_and_paid_gold(self):
        from collections import defaultdict
        game = self.recovery()
        state = game.state
        a,b = [c for c in state.cities.values() if c.owner=='wei'][:2]
        a.gold = a.grain = 1000
        state.extension['logistics']['cities'][a.id]['policy'].update(max_gold=500, reserve_gold=0)
        op = transport_candidates.Pass(game, state, 'wei', efficient=True)
        op.lane_reasons = defaultdict(Counter)
        budget = dict(reserved_grain=0, wage_gold=1000)
        plan = SimpleNamespace(budgets={a.id:budget}, cities={b.id:SimpleNamespace(receipts={})})
        gold = Demand('wei', 'city', b.id, 1, op.now+10, 0, 0, gold=60)
        mixed = replace(gold, remaining=100, requested=100, installments=((op.now+10,100),))
        raw = (a.id, 1, 'land', dict(path=[a.id,b.id]), 0, 500, 500, 0, 0)
        with patch.object(op,'trip',return_value=(3, 3, 3, 10, None, None)), patch.object(
                transport_candidates, 'Candidate', wraps=Candidate) as construct:
            self.assertIsNone(op._ordinary(gold,plan,raw,None))
            budget['wage_gold'] = 0
            self.assertIsNone(op._ordinary(mixed,plan,raw,None))
            budget['reserved_grain'] = 998
            self.assertIsNone(op._ordinary(mixed,plan,raw,None))
            self.assertEqual(construct.call_count,0)
            self.assertEqual(list(op.lane_reasons[a.id,b.id].items()), [
                ('too_late_or_already_covered',2), ('insufficient_return_rations',1)])
            budget['reserved_grain'] = 0
            issued = op._ordinary(gold,plan,raw,None)
            self.assertTrue(op._usable(issued))
            self.assertEqual((issued.gold,issued.net,construct.call_count),(60,0,1))

    def test_fresh_single_source_reuses_only_verified_physics(self):
        from remake import grain_market, supply_batch, winter_weather
        from remake.transport_offer_cache import CityOfferCache

        game = self.game(version=coordination.CONSUMPTION, capacity=True,
                         regional_market_rules_version=301, strategic_granary_rules_version=3021,
                         strategic_granary_options={'proactive': True},
                         weather_rules_version=23, weather_forecast_version=231)
        state = game.state
        state.phase, state.month = 'ai', 7
        weather = state.extension[winter_weather.POOL]
        for row in weather['regions'].values():
            row.update(depth=0, severity=0, cold=0)
        for row in weather['ice'].values():
            row.update(index=0, state=0)
        keys = [k for k,c in state.cities.items() if c.owner == 'wei']
        for key in keys:
            state.cities[key].grain = 0 if key == keys[0] else 65000
            state.extension['logistics']['cities'][key]['policy'].update(
                enabled=True, max_grain=15000, max_officers=1)
            grain_market.row(state, key)['stock'] = 20000
        op = transport_candidates.Pass(game, state, 'wei', efficient=False,
                                       features=state.extension[coordination.POOL]['features'])
        cache = op.city_offers = CityOfferCache()
        demand = Demand('wei', 'city', keys[0], 1, 100, 2400, 2400,
                        channels=('local','ordinary','granary','regional'))
        with game._strategy_routes(), grain_units.using(state):
            plan = faction_economy.plan(game, state, 'wei', coordinated=True, granary=True)
            with patch.object(grain_dispatch, '_reverse_shipments', wraps=grain_dispatch._reverse_shipments) as scans:
                first = op.build([demand], plan, None, None, set())
                facts = op.route_facts
                self.assertTrue(facts.outlooks)
                self.assertEqual(op.build([demand], plan, None, None, set()), first)
                self.assertEqual(scans.call_count, 1)
                donor = next(v for _,_,rows,_ in cache.lanes.values() for v in rows if v.channel=='ordinary')
                cache.dirty.add(donor.source)
                op.next_plan()
                with patch.object(supply_batch, 'RouteBatch', wraps=supply_batch.RouteBatch) as batches:
                    op.build([demand], plan, None, None, set())
                self.assertEqual(batches.call_count, 1)
                self.assertEqual(scans.call_count, 2)
                self.assertIs(op.route_facts, facts)

            # Another phase has a new budget and lane cache but the same
            # dated routes. Rebuild the offers without repricing the legs.
            other = transport_candidates.Pass(game, state, 'wei', efficient=False,
                                               features=op.features)
            other.city_offers = CityOfferCache()
            self.assertTrue(facts.options and facts.trips)
            with patch.object(logistics, '_safe_options', wraps=logistics._safe_options) as choices:
                self.assertEqual(other.build([demand], plan, None, None, set()), first)
                choices.assert_not_called()
            self.assertIs(other.route_facts, facts)
            self.assertEqual(other.work['measured_trips'], 0)
            self.assertGreater(other.work['trip_cache_hits'], 0)

            for ident in state.cities[donor.source].roster.officer_ids:
                state.extension['officer_actions'][str(ident)] = state.turn
            cache.dirty.add(donor.source)
            op.next_plan()
            op.build([demand], plan, None, None, set())
            self.assertIs(op.route_facts, facts)
            self.assertFalse(cache.lanes[donor.source, demand.target][2])

            # No change of tick. A new weather report or changed ownership
            # must still replace the physical facts before the next lookup.
            weather['regions']['liaodong'].update(severity=1, depth=2)
            op.next_plan()
            op.build([], plan, None, None, set())
            self.assertIsNot(op.route_facts, facts)
            frozen = op.route_facts
            state.cities[donor.source].owner = 'neutral'
            op.next_plan()
            op.build([], plan, None, None, set())
            self.assertIsNot(op.route_facts, frozen)

    def test_only_the_final_read_without_an_attempt_can_feed_the_next_decision(self):
        game = self.game(version=coordination.CONSUMPTION, capacity=True,
                         regional_market_rules_version=301, strategic_granary_rules_version=3021,
                         weather_rules_version=23, weather_forecast_version=231)
        state = game.state
        state.phase = 'ai'
        target, source = [c for c in state.cities.values() if c.owner == 'wei'][:2]
        need = Demand('wei', 'city', target.id, 1, 100, 500, 500, installments=((20, 500),), channels=('ordinary',))
        candidate = offer(need, source.id)
        def attempt(success):
            # Even the refused branch can have paid for a partial purchase.
            source.grain -= 500
            return success, success, None if success else 'rejected'

        with game._strategy_routes(), grain_units.using(state), patch.object(
                coordination, '_discover', return_value=([need], None, None)):
            for accepted in (True, False):
                handoff = {}
                with (patch.object(transport_candidates.Pass, 'build', side_effect=[[candidate], []]),
                      patch.object(coordination, '_commit', side_effect=lambda *_: attempt(accepted)) as order,
                      patch.object(faction_economy, 'plan', wraps=faction_economy.plan) as reads):
                    self.assertEqual(coordination._run_recovery(game, state, 'wei', 'followup', handoff), accepted)
                    self.assertEqual(reads.call_count, 2 if accepted else 1)
                    self.assertEqual(order.call_count, 1)
                if accepted:
                    self.assertEqual(handoff['wei'].budgets[source.id]['stock'], source.grain)
                    self.assertEqual(handoff['wei'], faction_economy.plan(
                        game, state, 'wei', granary=True, coordinated=True))
                else:
                    self.assertEqual(handoff, {})

    def test_empty_rescue_pass_and_repeated_unshipped_requirements(self):
        from remake import convoy_relief
        game = self.game()
        state = game.state
        state.phase = 'ai'
        with game._strategy_routes(), grain_units.using(state):
            with patch.object(convoy_relief.emergency, 'Review') as review:
                convoy_relief.Planner(game, state, 'wei', coordinated=True)
                review.assert_not_called()
            plan = faction_economy.plan(game, state, 'wei', coordinated=True)
            key = next(iter(plan.budgets))
            city, row = state.cities[key], plan.cities[key]
            city.grain = 0
            row.timeline = ((0, 100, 1),)
            row.gaps = [(1, 100)]
            with patch.object(faction_economy, 'balance', wraps=faction_economy.balance) as priced:
                self.assertEqual(city_shortage(game, state, plan, key).requested, 100)
                self.assertEqual(city_shortage(game, state, plan, key).requested, 100)
                self.assertEqual(priced.call_count, 1)
                row.timeline = ((0, 120, 1),)
                self.assertEqual(city_shortage(game, state, plan, key).requested, 120)
                city.grain = plan.budgets[key]['reserved_grain'] + 200
                self.assertIsNone(city_shortage(game, state, plan, key))
                self.assertEqual(priced.call_count, 3)

    def test_fresh_procurement_index_tracks_pending_and_same_turn_purchases(self):
        from remake.transport_offer_cache import CityOfferCache
        game = self.recovery(regional_market_rules_version=301)
        state = game.state
        source, target = [k for k,c in state.cities.items() if c.owner=='wei'][:2]
        plan = faction_economy.plan(game, state, 'wei', coordinated=True)
        cache = CityOfferCache()
        quote = dict(owner='wei', source=source, target=target, purpose='procurement')
        entry = dict(quote, created=state.turn-1, status='dispatched')
        regional_market._orders(state)['1'] = entry
        for status, created, expected in [('dispatched', state.turn-1, True),
                                           ('delivered', state.turn-1, False), ('delivered', state.turn, True)]:
            entry.update(status=status, created=created)
            cache.refresh(state, 'wei', plan)
            self.assertEqual(cache.conflicts(state, quote), expected)
            for order in (quote, dict(quote, source=target, target=source), dict(quote, owner='wu'),
                          dict(quote, purpose='trade')):
                self.assertEqual(cache.conflicts(state, order), regional_market.conflicts(state, order))
        cache.clear()
        self.assertIsNone(cache.reverse)
        self.assertTrue(cache.conflicts(state, quote))

    def test_escort_eligibility_shared_across_locked_and_absent_choices_until_replan(self):
        from remake.supply_sources import SupplySources
        game = self.recovery(capacity=True)
        state = game.state
        city = max((c for c in state.cities.values() if c.owner == 'wei'),
                   key=lambda c: len(c.roster.officer_ids))
        choices = logistics._eligible(game, state, city, absent=(), automatic=True, capacity_checks=True)
        first, second = sorted(choices, key=logistics._key)[:2]
        for ident in choices:
            state.officers[ident].troops = 12
        context = SupplySources(game, state, 'wei')
        def pick(absent, locked, key=logistics._key):
            return context.pick(game, state, city, dict(reserve_officers=0), absent, locked, key)

        with patch.object(logistics, '_eligible', wraps=logistics._eligible) as eligible:
            self.assertEqual(pick((), {first}), second)
            self.assertEqual(pick({first}, ()), second)
            self.assertEqual(pick((), ()), first)
            self.assertEqual(pick((), (), lambda i: i != second), second)
            self.assertEqual(eligible.call_count, 1)
            state.officers[second].troops = 1
            context = SupplySources(game, state, 'wei')
            self.assertEqual(pick((), ()), second)
            self.assertEqual(eligible.call_count, 2)

    def test_replanning_rechecks_grain_committed_to_marches(self):
        from remake.supply_sources import SupplySources
        game = self.recovery(capacity=True)
        state = game.state
        city = next(c for c in state.cities.values() if c.owner == 'wei')
        city.grain = 700
        held = dict(city=city.id, reserved=500, army=1)
        with patch.object(staging_supply, 'active', return_value=[held]) as active:
            for quantity in (500, 680, 800, 0):
                held['reserved'] = quantity
                context = SupplySources(game, state, 'wei')
                active.reset_mock()
                for _ in range(2):
                    self.assertEqual(context.unstaged(state, city), max(0, 700 - quantity))
                active.assert_called_once_with(state)

    def test_replay_reprices_only_changed_pairs_and_preserves_repeated_blockers(self):
        from remake.transport_offer_cache import CityOfferCache
        game = self.recovery()
        state = game.state
        state.phase = 'ai'
        op = transport_candidates.Pass(game, state, 'wei', efficient=False)
        op.city_offers = CityOfferCache()
        keys = [str(i) for i in range(130)]
        requests = [Demand('wei', 'city', key, 1, 30, 100, 100) for key in keys[-2:]]
        reverse, holds = set(), []
        priced = []

        def quote(batch, plan, *, sources):
            for req in batch:
                for source in sources:
                    priced.append((source, req.target))
                    reasons = op._reasons(req, source)
                    if (source, req.target) in reverse:
                        reasons['reverse'] += 1
                    else:
                        reasons['late'] += 1
                        reasons['late'] += 1
            return ()

        def replay():
            op.next_plan()
            priced.clear()
            plan = SimpleNamespace(budgets=dict.fromkeys(keys, 1), cities=dict.fromkeys(keys, 1))
            self.assertEqual(list(op._city_offer_page(requests, plan)), [])
            for req in requests:
                expected = [('late', 260)]
                if ('0', req.target) in reverse:
                    expected = [('late', 258), ('reverse', 1)]
                self.assertEqual(list(op.failures[req.key].items()), expected)

        with (patch.object(op, '_city_routes', side_effect=quote),
              patch.object(command_books, 'remaining', return_value=3) as books,
              patch.object(grain_dispatch, '_reverse_shipments', return_value=reverse),
              patch('remake.market_pricing.stage', return_value=0),
              patch('remake.strategic_granary.commitments', return_value=holds)):
            replay()
            self.assertEqual(len(priced), 260)
            replay()
            self.assertEqual(priced, [])
            reverse.add(('0', '128'))
            replay()
            self.assertEqual(priced, [('0', '128')])
            reverse.clear()
            replay()
            holds.append(dict(owner='wei', source='1', target='65', id=1, load=100, rations=5))
            replay()
            self.assertCountEqual(priced, [(a, b) for a in ('1', '65') for b in keys[-2:]])
            books.return_value = 1
            replay()
            self.assertEqual(len(priced), 260)

    def test_fresh_rejections_preserve_repeated_reasons_and_lane_order(self):
        from remake.transport_offer_cache import CityOfferCache
        game = self.recovery()
        state = game.state
        state.phase = 'ai'
        op = transport_candidates.Pass(game, state, 'wei', efficient=False)
        op.city_offers = CityOfferCache()
        keys = sorted(k for k,c in state.cities.items() if c.owner=='wei')[:3]
        demand = Demand('wei','city',keys[-1],1,20,100,100)
        plan = SimpleNamespace(budgets=dict.fromkeys(keys,1), cities=dict.fromkeys(keys,1))
        def quote(requests, plan, *, sources):
            for key in keys:
                if key in sources:
                    hits = op._reasons(requests[0],key)
                    hits['staff' if key==keys[0] else 'route'] += 1
                    hits['late'] += 1
                    hits['late'] += 1
            return ()
        with patch.object(op, '_city_routes', side_effect=quote):
            for change in (False, False, True):
                if change:
                    op.city_offers.dirty.add(keys[0])
                op.next_plan()
                self.assertEqual(list(op._city_offer_page([demand],plan)), [])
                expected = [('route',2), ('late',6), ('staff',1)] if change else [
                    ('staff',1), ('late',6), ('route',2)]
                self.assertEqual(list(op.failures[demand.key].items()), expected)

    def game(self, *, enabled=True, capacity=False, faction='observer', version=3041, **rules):
        engine = Headless(Catalog(ROOT/'game/data/campaigns/208-10.json'), record_journal=False)
        kwargs = {coordination.FIELD: version} if enabled else {}
        if capacity:
            kwargs.update(transport_capacity_rules_version=303)
        engine.command('new', dict(faction=faction, seed=2026, lifespan='none', **kwargs, **rules), 0)
        return engine

    def test_wide_batch_keeps_all_channel_offers_payments_and_rejections(self):
        from remake import grain_market, supply_batch, transport_capacity, winter_weather
        from remake.transport_offer_cache import CityOfferCache
        from contextlib import nullcontext

        game = self.game(version=coordination.CONSUMPTION, capacity=True,
                         regional_market_rules_version=301, strategic_granary_rules_version=3021,
                         strategic_granary_options={'proactive':True},
                         weather_rules_version=23, weather_forecast_version=231)
        state = game.state
        state.phase, state.month = 'ai', 7
        keys = [k for k,c in state.cities.items() if c.owner=='wei']
        weather = state.extension[winter_weather.POOL]
        for row in weather['regions'].values():
            row.update(depth=0,severity=0)
        for row in weather['ice'].values():
            row.update(index=0,state=0)
        for key in keys:
            state.cities[key].grain = 0 if key in keys[:3] else 65000
            policy = state.extension['logistics']['cities'][key]['policy']
            policy.update(enabled=True,max_grain=15000,max_officers=1)
            grain_market.row(state, key)['stock'] = 20000
        demands = [Demand('wei','city',key,1,100,2400,2400,
                          channels=('local','ordinary','granary','regional')) for key in keys[:3]]

        def compare():
            before = game.to_dict()
            plan = faction_economy.plan(game,state,'wei',coordinated=True,granary=True)
            results, checks = [], []
            for enabled in (False, True):
                op = transport_candidates.Pass(game,state,'wei',efficient=False,
                                              features=state.extension[coordination.POOL]['features'])
                op.city_offers = CityOfferCache()
                with (nullcontext() if enabled else patch.object(supply_batch,'RouteBatch',return_value=None),
                      patch.object(logistics,'_safe_options',wraps=logistics._safe_options) as choices,
                      patch.object(transport_capacity,'physical',wraps=transport_capacity.physical) as physical):
                    selected = op.build(demands,plan,None,None,set())
                checks.append((choices.call_count,physical.call_count))
                lanes = [(k,rows,list(blocked.items()) if blocked else [])
                         for k,(_,_,rows,blocked) in op.city_offers.lanes.items()]
                results.append((selected,lanes,[(k,list(v.items())) for k,v in op.failures.items()]))
                self.assertEqual(game.to_dict(),before)
            self.assertEqual(*results)
            for shared, separate in zip(checks[1], checks[0]):
                self.assertGreater(shared,0)
                self.assertLess(shared,separate)
            return [offer for _,offers,_ in results[1][1] for offer in offers]

        with grain_units.using(state):
            prices = compare()
            self.assertEqual({v.channel for v in prices}, {'ordinary','granary','regional','local'})
            donor = next(v for v in prices if v.channel=='ordinary')
            # Same date, different funds, personnel, slots, ice and weather.
            state.cities[donor.source].grain = 0
            state.cities[donor.source].gold = 0
            state.extension['officer_actions'][str(donor.escorts[0])] = state.turn
            state.extension['logistics']['cities'][donor.source]['last_dispatch_turn'] = state.turn
            for cell in weather['regions'].values():
                cell.update(depth=2,severity=1)
            for cell in weather['ice'].values():
                cell.update(index=10000,state=3)
            changed = compare()
            self.assertFalse(any(o.source==donor.source for o in changed))
            self.assertNotEqual(prices,changed)

    def test_only_wide_fresh_groups_use_batch_and_restart_after_interruption(self):
        from remake import supply_batch
        game = self.game(version=coordination.CONSUMPTION, capacity=True,
                         weather_rules_version=23, weather_forecast_version=231)
        state = game.state
        state.phase = 'ai'
        keys = [k for k,c in state.cities.items() if c.owner=='wei']
        op = transport_candidates.Pass(game,state,'wei',efficient=False,
                                      features=state.extension[coordination.POOL]['features'])
        demand = Demand('wei','city',keys[0],1,100,50,50,channels=('ordinary',))
        with grain_units.using(state):
            plan = faction_economy.plan(game,state,'wei',coordinated=True)
            def run(n):
                return list(op._city_routes([demand],plan,sources=frozenset(keys[:n])))
            with patch.object(supply_batch,'RouteBatch',wraps=supply_batch.RouteBatch) as build:
                run(1)
                run(2)
                build.assert_not_called()
                with patch.object(grain_dispatch,'_options',side_effect=RuntimeError('interrupt')):
                    with self.assertRaisesRegex(RuntimeError,'interrupt'):
                        run(3)
                self.assertEqual(build.call_count,1)
                op.next_plan()
                run(3)
                self.assertEqual(build.call_count,2)

    def test_same_plan_shares_policy_and_escort_checks_but_honors_each_channel(self):
        from remake import granary_planning, supply_sources, transport_capacity
        game = self.recovery(capacity=True, strategic_granary_rules_version=3021)
        state = game.state
        state.phase = 'ai'
        city = max((c for c in state.cities.values() if c.owner=='wei'), key=lambda c:len(c.roster.officer_ids))
        policy = state.extension['logistics']['cities'][city.id]['policy']
        policy.update(enabled=True, max_grain=50000, max_officers=1, reserve_officers=0)
        city.grain = 80000
        plan = faction_economy.plan(game,state,'wei',coordinated=True,granary=True)

        def network(ctx):
            return granary_planning.Network(game,state,'wei',plan,automatic=True,quote_only=True,context=ctx)

        expected = network(None)._donor(city.id,0)
        self.assertIsNone(expected[1])
        first = expected[0][2]
        ctx = supply_sources.SupplySources(game,state,'wei')
        with (patch.object(transport_capacity,'ai_policy',wraps=transport_capacity.ai_policy) as policies,
              patch.object(logistics,'_eligible',wraps=logistics._eligible) as staff):
            shared = network(ctx)
            p = ctx.policy(state,city,automatic=True)
            self.assertEqual(shared._donor(city.id,0),expected)
            self.assertEqual(ctx.pick(game,state,city,p,ctx.absent_troops,shared.granary_locks,logistics._key),first)
            self.assertNotEqual(ctx.pick(game,state,city,p,{first},shared.granary_locks,logistics._key),first)
            self.assertNotEqual(ctx.pick(game,state,city,p,(),{first},logistics._key),first)
            self.assertEqual((staff.call_count,policies.call_count),(1,1))
        state.extension['officer_actions'][str(first)] = state.turn
        city.grain = 0
        changed = network(supply_sources.SupplySources(game,state,'wei'))
        with patch.object(changed,'city_profile',side_effect=AssertionError('already below both floors')):
            self.assertEqual(changed._donor(city.id,0,may_release=True),(None,'source_safety'))
        policy['reserve_officers'] = len(city.roster.officer_ids)
        fresh = network(supply_sources.SupplySources(game,state,'wei'))
        scalar = network(None)
        with patch.object(logistics,'_eligible',side_effect=AssertionError('cannot spare an escort')):
            self.assertEqual(fresh._donor(city.id,0),scalar._donor(city.id,0))
        self.assertEqual(fresh.escort_exclusions,scalar.escort_exclusions)
        self.assertIn('below_minimum_retained_officers',fresh.escort_exclusions[city.id])

    def test_same_turn_staging_index_respects_multiple_nodes_expiry_and_retreat(self):
        from remake import supply_sources
        game = self.recovery(capacity=True)
        state = game.state
        city,other = [c for c in state.cities.values() if c.owner=='wei'][:2]
        city.grain, other.grain = 1000, 150
        path = [city.id,other.id,city.id]
        unit = dict(id=1111,owner='wei',officers=[],status='outbound',departure_turn=1,
                    quote={'path':path},supply=dict(route_days=1,clock_tick=1,retreat_requested=False))
        state.extension['travel']['marches'].append(unit)
        booking = dict(city=city.id,owner='wei',army=1111,turn=1,route_day=1,path=path,reserved=210,expires=2)
        state.extension[staging_supply.FIELD] = [
            booking,dict(booking,route_day=4,reserved=140,expires=5),
            dict(booking,city=other.id,route_day=2,reserved=200,expires=3)]
        op = transport_candidates.Pass(game,state,'wei',efficient=False)
        def read():
            op.next_plan()
            op.sources = supply_sources.SupplySources(game,state,'wei')
            with patch.object(staging_supply,'active',wraps=staging_supply.active) as visits:
                values = [op.sources.unstaged(state,c) for c in (city,other,city)]
                self.assertEqual(visits.call_count,1)
            self.assertEqual(values,[staging_supply.available(state,c) for c in (city,other,city)])
            return values[:2]
        self.assertEqual(read(),[650,0])
        unit['supply']['clock_tick'] = 2
        self.assertEqual(read(),[860,0])
        unit['supply']['retreat_requested'] = True
        self.assertEqual(read(),[1000,150])

    def test_shadow_matches_old_rules_through_actual_turns(self):
        control, shadow = self.game(enabled=False), self.game(enabled=False)
        observed = Counter()
        for _ in range(3):
            control.command('observe_turn', {}, control.revision)
            with coordination.observing(lambda kind, _row: observed.update((kind,)), shadow=True):
                shadow.command('observe_turn', {}, shadow.revision)
            self.assertEqual(shadow.export_save(), control.export_save())
        self.assertGreater(observed['scheduler'], 0)
        self.assertNotIn(coordination.POOL, shadow.state.extension)

    def test_version_is_independent_and_reads_both_save_formats_across_backends(self):
        game = self.game()
        for other in ('transport_capacity_rules_version', 'transshipment_rules_version',
                      'weather_forecast_version', 'strategic_granary_rules_version'):
            self.assertNotIn(other, game.state.extension)
        game.command('observe_turn', {}, game.revision)
        self.assertEqual(game.state.extension[coordination.FIELD], 3041)
        with using_backend('auto'):
            native = backend_status()['engine'] == 'rust'
        for packed in (False, True):
            with self.subTest(compact=packed):
                saved = game.export_save(compact=packed)
                for backend in ('python', 'rust'):
                    if backend == 'rust' and not native:
                        continue
                    with using_backend(backend):
                        restored = Headless(game.catalog, record_journal=False)
                        restored.load_save(saved, 0)
                        self.assertEqual(restored.export_save(compact=packed), saved)
                        restored.command('observe_turn', {}, restored.revision)
                        domain = verified_save_content(restored.export_save(compact=packed))
                        if backend == 'python':
                            expected = domain
                        else:
                            self.assertEqual(domain, expected)

    def test_cannot_run_the_same_phase_twice_or_issue_player_orders(self):
        game = self.game(faction='wu')
        game.command('end_turn', {}, game.revision)
        state = game.state
        with grain_units.using(state):
            domestic.prepare_ai(game, state, 'wei')
            city = next(key for key, row in state.cities.items() if row.owner == 'wei')
            coordination.request(state, 'wei', city, 100_000, 800, 3)
            coordination.run(game, state, 'wei', 'urgent')
            before = game.export_save()
            restored = Headless(game.catalog, record_journal=False)
            restored.load_save(before, 0)
            self.assertFalse(coordination.run(restored, restored.state, 'wei', 'urgent'))
            self.assertFalse(coordination.run(restored, restored.state, 'wu', 'urgent'))
            self.assertEqual(restored.export_save(), before)

    def test_timeline_counts_each_installment_once_and_keeps_uncertain_grain_conditional(self):
        from types import SimpleNamespace
        state = self.game().state
        city = state.cities['jiangxia']
        city.grain = 0
        timeline = [(0, 100, 120), (0, 100, 0), (0, 80, 0)]
        gaps, _, _ = faction_economy.balance(0, timeline)
        forecast = SimpleNamespace(timeline=timeline, first_missing=100, gaps=gaps, conditional_receipts={1: 40})
        plan = SimpleNamespace(owner=city.owner, cities={city.id: forecast}, budgets={city.id: {'reserved_grain': 0}})
        row = city_shortage(None, state, plan, city.id)
        self.assertEqual((row.requested, row.reliable, row.conditional, row.remaining), (280, 120, 40, 160))
        self.assertEqual(row.channels, ('local', 'ordinary', 'granary', 'regional'))
        self.assertEqual((row.after(row.deadline-1), row.after(row.deadline)), (160, 60))
        self.assertNotEqual(row.key, Demand(city.owner, 'march', 1, 0, row.deadline, 500, 500).key)
        forecast.timeline = [(0, 0, 200), (0, 100, 0)]
        forecast.gaps = faction_economy.balance(0, forecast.timeline)[0]
        covered = city_shortage(None, state, plan, city.id)
        self.assertEqual((covered.reliable, covered.remaining), (100, 0))

    def test_real_convoy_uses_one_book_actual_escort_and_safe_source_stock(self):
        import test_remake_logistics as fixtures

        game = Headless(fixtures.transport_catalog(rear=True), record_journal=False)
        game.command('new', dict(faction='wei', seed=2026, **{coordination.FIELD: 3041}), 0)
        fixtures.LogisticsTests().fill(game, 'xiangyang', 6)
        game.command('end_turn', {}, game.revision)
        state = game.state
        source, target = (state.cities[k] for k in ('xiangyang', 'nanjun'))
        source.grain, target.grain, target.gold = 150_000, 0, 0
        with grain_units.using(state):
            domestic.prepare_ai(game, state, source.owner)
            start = command_books.remaining(state, source.owner)
            quote_calls = []
            recorded = []
            real = logistics._supply_routes

            def supply_routes(game, state, owner, pairs, policy):
                quote_calls.append(tuple(pairs))
                return real(game, state, owner, pairs, policy)

            with coordination.observing(lambda event, row: recorded.append((event, row))), patch.object(
                    logistics, '_supply_routes', supply_routes):
                self.assertTrue(coordination.run(game, state, source.owner, 'urgent'))
            departures = [row for row in logistics._pool(state)['convoys'] if row['owner'] == source.owner]
            self.assertEqual(len(departures), 1)
            row, = departures
            self.assertEqual((row['source'], row['target']), (source.id, target.id))
            self.assertEqual(command_books.remaining(state, source.owner), start - 1)
            self.assertEqual(source.grain, 150_000 - row['cargo']['grain'] - row['journeys'][0]['supply']['loaded'])
            self.assertEqual(state.extension['officer_actions'][str(row['officers'][0])], state.turn)
            self.assertTrue(quote_calls)
            self.assertFalse(coordination.run(game, state, source.owner, 'urgent'))
        game.validate(state)

    def test_granary_capacity_weather_and_transshipment_can_coexist(self):
        game = self.game(capacity=True, strategic_granary_rules_version=302,
                         regional_market_rules_version=301, weather_rules_version=23,
                         weather_forecast_version=231, transshipment_rules_version=304,
                         transport_emergency_rules_version=222)
        for _ in range(2):
            game.command('observe_turn', {}, game.revision)
        expected = {
            key: game.state.extension[key] for key in (
                'strategic_granary_rules_version', 'regional_market_rules_version', 'weather_rules_version',
                'weather_forecast_version', 'transport_emergency_rules_version',
                'transshipment_rules_version', 'transport_capacity_rules_version', coordination.FIELD)
        }
        self.assertEqual(list(expected.values()), [302, 301, 23, 231, 222, 304, 303, 3041])
        self.assertEqual(game.state.extension['transshipment']['plans'], {})

    def test_one_receipt_may_credit_only_one_episode_and_excludes_returns(self):
        game = self.game()
        state = game.state
        city = state.cities['danyang']
        ledger = state.extension[coordination.POOL]['convoys']
        link = dict(owner=city.owner, key='city', demand='episode', kind='city', target=city.id,
                    deadline=20, cap=600, channel='ordinary')
        convoy = dict(id=21, target=city.id, target_march=None)
        output = []
        with coordination.observing(lambda event, row: output.append((event, row))):
            ledger['21'] = link
            coordination.transport_event(state, 'transport_arrived', convoy, 710, tick=10)
            coordination.transport_event(state, 'transport_arrived', convoy, 710, tick=10)
            ledger['21'] = dict(link)
            coordination.transport_event(state, 'transport_returned', convoy, 120)
            ledger['21'] = dict(link)
            state.cities[city.id].owner = 'wei'
            coordination.transport_event(state, 'transport_arrived', convoy, 50, tick=11)
        self.assertEqual([(row['credited'], row['unallocated']) for _, row in output],
                         [(600, 110), (0, 120), (0, 50)])
        self.assertEqual(state.extension[coordination.POOL]['completed'][link['owner']], 1)

    def test_market_failure_keeps_purchased_stock_and_does_not_debit_dispatch(self):
        from remake import facilities, market_pricing, grain_market
        from remake.regional_procurement import Planner
        game = self.game()
        state = game.state
        state.phase = 'ai'
        target = state.cities['danyang']
        owner = target.owner
        domestic.prepare_ai(game, state, owner)
        market_pricing.initialize(state, market_pricing.PROCUREMENT)
        with grain_units.using(state):
            # The actual regional market requires stock plus both orders.
            capital = state.cities['lujiang']
            capital.gold = 20_000
            capital.grain = 50_000
            market = grain_market.row(state, capital.id)
            self.assertGreater(market['stock'], 0)
            plan = faction_economy.plan(game, state, owner, coordinated=True)
            options, _ = Planner(game, state, owner, decision=plan, automatic=True).options(target, 1000, deadline=30)
            self.assertTrue(options)
            quote = options[0]
            source = state.cities[quote['source']]
            before = source.grain, source.gold, command_books.remaining(state, owner)
            expected = facilities.emergency_quote(game, state, source, quote['cargo'])
            candidate = replace(offer(Demand(owner, 'city', target.id, 1, 70, 1000, 1000),
                                      source.id, quote['actor'], channel='regional', books=2), offer=quote)
            with patch.object(logistics, 'dispatch', side_effect=GameError('test revalidation failure')):
                result = transport_candidates.commit(game, state, candidate)
            self.assertEqual(result, (None, 0, expected['grain']))
            self.assertEqual((source.grain, source.gold, command_books.remaining(state, owner)),
                             (before[0]+expected['grain'], before[1]-expected['gold'], before[2]-1))
            self.assertFalse(list(logistics._pool(state)['convoys']))
            self.assertTrue(regional_market.conflicts(state, quote))

    def test_priority_keeps_unique_donor_and_defers_tiny_discretionary_freight(self):
        first = Demand('han', 'city', 'x', 1, 30, 500, 500)
        second = Demand('han', 'city', 'y', 1, 40, 500, 500)
        preferred, alternative = offer(first), offer(first, 'b', 'clerk-000001')
        sole = offer(second)
        self.assertIs(select([preferred, alternative, sole], 2, efficient=True), alternative)
        discretionary = replace(first, priority=5)
        game = self.game()
        logic = transport_candidates.Pass(game, game.state, 'han', efficient=True)
        self.assertFalse(logic._usable(offer(discretionary, net=7)))
        self.assertTrue(logic._usable(offer(first, net=7)))
        self.assertIsNone(select([offer(discretionary, books=2)], 2, efficient=True, reserve_for_orders=1))
        self.assertIs(select([sole], 1, efficient=True, reserve_for_orders=1), sole)

    def test_bounded_deterministic_conflicts_in_1200_resource_draws(self):
        rng = Random(3041)
        for _ in range(1200):
            books, reserve = rng.randrange(7), rng.randrange(3)
            demands = [Demand('han', 'city', str(i), rng.randrange(7), rng.randrange(11, 61), 500, 500)
                       for i in range(4)]
            choices = [offer(rng.choice(demands), str(rng.randrange(3)),
                             rng.choice((1, 2, 'clerk-000001')), books=rng.randrange(1, 3), net=rng.randrange(501))
                       for i in range(8)]
            # A candidate's stable identity is unique within a real planning pass.
            choices = list({row.key: row for row in choices}.values())
            picked = select(choices, books, efficient=True, reserve_for_orders=reserve)
            self.assertEqual(select(reversed(choices), books, efficient=True, reserve_for_orders=reserve), picked)
            if picked is not None:
                self.assertLessEqual(picked.command_books, books-(reserve if picked.demand.priority >= 3 else 0))
                self.assertFalse(compatible(picked, picked, books))
                for other in choices:
                    if compatible(picked, other, books):
                        self.assertNotEqual(other.source, picked.source)
                        self.assertNotEqual(other.escorts, picked.escorts)
                        self.assertNotEqual(other.demand.key, picked.demand.key)

    def recovery(self, features=None, **rules):
        flags = {} if features is None else {coordination.OPTIONS: {
            'features': {key: key in features for key in coordination.FEATURES}}}
        return self.game(version=coordination.RECOVERY, **flags, **rules)

    def test_pagination_checks_the_thirteenth_demand_and_refreshes_completed_demands(self):
        game = self.recovery({'pagination'})
        state = game.state
        state.phase = 'ai'
        owner = 'wei'
        keys = sorted(key for key, city in state.cities.items() if city.owner == owner)[:14]
        self.assertEqual(len(keys), 14)
        missing = {key: Demand(owner, 'city', key, 1 if i < 13 else 2, 40+i, 500, 500)
                   for i, key in enumerate(keys)}
        blocked, priority = keys[:12], keys[12]
        visited, launched, events = [], [], []

        def build(*args):
            page = args[0]
            visited.append(tuple(row.target for row in page))
            return [offer(row) for row in page if row.target not in blocked]

        def commit(_game, _state, row):
            launched.append(row.demand.target)
            del missing[row.demand.target]
            return True, True, None

        with (patch.object(coordination, '_discover', side_effect=lambda *_:
                            (list(missing.values()), None, None)),
              patch.object(transport_candidates.Pass, 'build', side_effect=build),
              patch.object(coordination, '_commit', side_effect=commit),
              coordination.observing(lambda event, row: events.append((event, row)))):
            with grain_units.using(state):
                self.assertTrue(coordination.run(game, state, owner, 'urgent'))
                self.assertFalse(coordination.run(game, state, owner, 'urgent'))
        self.assertEqual(visited[:2], [tuple(blocked), (priority,)])
        self.assertEqual(launched, keys[12:])
        self.assertTrue(any(e == 'demand' and row['outcome'] == 'checked_no_executable_quote'
                            for e, row in events))

    def test_invalid_quote_tries_the_next_offer_and_partial_purchase_rebuilds(self):
        for paid in (False, True):
            with self.subTest(paid=paid):
                game = self.recovery({'pagination'})
                state = game.state
                state.phase = 'ai'
                target = next(city.id for city in state.cities.values() if city.owner == 'wei')
                demand = Demand('wei', 'city', target, 1, 30, 500, 500)
                rows = [offer(demand, 'a'), offer(demand, 'b')]
                calls = []
                live = True

                def build(demands, plan, army, convoys, refused):
                    return [row for row in rows if row.key not in refused]

                def commit(_, __, candidate):
                    nonlocal live
                    calls.append(candidate.source)
                    if candidate.source == 'a':
                        return False, paid, 'compound_purchase_retained' if paid else 'stale_quote'
                    live = False
                    return True, True, None

                with (patch.object(coordination, '_discover', side_effect=lambda *_:
                                    ([demand] if live else [], None, None)),
                      patch.object(transport_candidates.Pass, 'build', side_effect=build) as search,
                      patch.object(coordination, '_commit', side_effect=commit),
                      grain_units.using(state)):
                    self.assertTrue(coordination.run(game, state, 'wei', 'urgent'))
                self.assertEqual(calls, ['a', 'b'])
                self.assertEqual(search.call_count, 2 if paid else 1)

    def test_budget_deferral_is_distinct_from_a_failed_quote(self):
        game = self.recovery({'pagination'})
        state = game.state
        state.phase = 'ai'
        keys = [key for key, city in state.cities.items() if city.owner == 'wei'][:13]
        rows = [Demand('wei', 'city', key, 1, 30, 500, 500) for key in keys]
        events = {}
        def observe(event, row):
            if event == 'demand':
                events[row['target']] = row['outcome']
        with (patch.object(coordination, '_discover', return_value=(rows, None, None)),
              patch.object(coordination, 'SEARCH_TARGETS', 12),
              patch.object(transport_candidates.Pass, 'build', return_value=[]),
              coordination.observing(observe), grain_units.using(state)):
            self.assertFalse(coordination.run(game, state, 'wei', 'urgent'))
        self.assertEqual(list(events.values()).count('search_budget'), 1)
        self.assertEqual(list(events.values()).count('checked_no_executable_quote'), 12)

    def test_ninth_route_and_alternative_source_survive_complete_candidate_search(self):
        game = self.recovery({'diversity'})
        operation = transport_candidates.Pass(game, game.state, 'wei', efficient=True, features={'diversity': True})
        demand = Demand('wei', 'city', 'danyang', 1, 30, 500, 500)
        routes = list(range(9))
        self.assertEqual([row for row in operation._route_shortlist(routes) if row == 8], [8])
        legacy = transport_candidates.Pass(game, game.state, 'wei', efficient=True)
        self.assertNotIn(8, legacy._route_shortlist(routes))
        raw = [offer(demand, 'a', officer) for officer in range(1, 6)]
        alternative = offer(demand, 'b', 6)
        with patch.object(operation, '_city_routes', return_value=raw+[alternative]):
            selected = operation.build([demand], None, None, None, set())
        self.assertIn(alternative, selected)
        self.assertEqual(len(selected), transport_candidates.MAX_OFFERS)
        other = offer(replace(demand, target='jiangxia', deadline=40))
        self.assertIs(select([*selected, other], 2, efficient=True), alternative)

    def test_requote_pays_higher_return_cost_with_a_smaller_legal_load(self):
        game = self.recovery({'requote'})
        operation = transport_candidates.Pass(game, game.state, 'wei', efficient=True, features={'requote': True})

        def shipment(row, amount, due, *, batch=None):
            self.assertIsNone(batch)
            return row['rations'], min(row['limit'], amount), due

        network = SimpleNamespace(shipment=shipment)
        demand = Demand('wei', 'city', 'henan', 1, 40, 800, 800, installments=((40, 800),))
        terms = dict(days=10, rations=100, limit=800, free=900, capacity={'physical_capacity': 730})
        events = []
        with logistics_strategy.observing(lambda kind, row: events.append((kind, row))):
            self.assertEqual(operation._granary_quote(network, terms, demand, (10, 21, 20, 200, None, None)),
                             (200, 530, 5))
            self.assertIsNone(operation._granary_quote(network, terms, demand, (10, 21, 20, 950, None, None)))
        [(kind, row)] = events
        self.assertEqual(kind, 'forecast_requote')
        self.assertEqual((row['previous_rations'], row['protected_rations'], row['load_limit']), (100, 200, 530))
        self.assertEqual(terms['rations'], 100)

    def test_actual_appointments_and_ordinary_reserves_do_not_masquerade_as_approved_orders(self):
        game = self.recovery({'preparation'})
        state = game.state
        city = next(city for city in state.cities.values() if city.owner == 'wei')
        enemy = next(c for c in state.cities.values() if c.owner not in ('wei', 'neutral'))
        owner = city.owner
        coordination.request(state, owner, city.id, 40_000, 900, 8, target=enemy.id, purpose='military_candidate')
        coordination.request(state, owner, city.id, 800, 10, 2)
        goals = state.extension[coordination.POOL]['support'][owner]['goals']
        with grain_units.using(state):
            plan = faction_economy.plan(game, state, owner, coordinated=True)
        from remake.transport_demands import preparations
        result = preparations(state, plan, goals)[city.id]
        self.assertEqual([(priority, due, kind, grain) for priority, due, _, kind, grain, _ in result],
                         [(5, 8, 'military_candidate', 40_000), (6, 2, 'front_reserve', 800)])
        enemy.owner = owner
        result = preparations(state, plan, goals)[city.id]
        self.assertEqual([row[3] for row in result], ['front_reserve'])

    def test_transit_honors_the_real_booking_and_never_draws_the_same_lock_twice(self):
        game = self.recovery({'transit'})
        state = game.state
        city = state.cities['jiangxia']
        city.grain = 1700
        rows = [dict(city=city.id, army=59, route_day=6, reserved=600),
                dict(city=city.id, army=60, route_day=8, reserved=300)]
        def bookings(_state, *, city):
            self.assertEqual(city, 'jiangxia')
            return (row for row in rows if row['city'] == city)

        with patch.object(staging_supply, 'active', side_effect=bookings):
            stock = staging_supply.available(state, city, army=59)
            self.assertEqual(stock, 1400)
            self.assertEqual(staging_supply.refill_budget(game, state, city, 59, 6, stock, {city.id: 700}),
                             (700, 600, 700))
            self.assertEqual(staging_supply.refill_budget(game, state, city, 59, 5, stock, {city.id: 700}),
                             (100, 0, 700))
            self.assertEqual(staging_supply.refill_budget(game, state, city, 61, 6, 800, {city.id: 850}),
                             (0, 0, 850))

    def test_powered_forward_receipt_does_not_reset_original_due_date_or_double_credit(self):
        game = self.recovery({})
        city = game.state.cities['jiangxia']
        state = game.state
        ledger = state.extension[coordination.POOL]['convoys']
        demand = Demand(city.owner, 'city', city.id, 1, 40, 500, 500, original=20,
                        installments=((20, 100), (40, 400)))
        link = dict(owner=city.owner, key=demand.key, demand=demand.episode, kind='city', target=city.id,
                    deadline=20, current_deadline=40, cap=500, original_cap=100, channel='ordinary')
        self.assertEqual(demand.original_balance(), 100)
        self.assertEqual(demand.after(20), 400)
        probe = dict(id=25, target=city.id, target_march=None)
        ledger['25'] = link
        events = []
        with coordination.observing(lambda kind, row: events.append((kind, row))):
            coordination.transport_event(state, 'transport_arrived', probe, 300, tick=20)
            coordination.transport_event(state, 'transport_arrived', probe, 300, tick=20)
        self.assertEqual(len(events), 1)
        self.assertEqual((events[0][1]['credited'], events[0][1]['timely'], events[0][1]['timely_current']),
                         (300, 0, 300))

    def test_short_emergency_life_saving_delivery_is_not_subject_to_stock_economics(self):
        game = self.recovery({'economics'})
        operation = transport_candidates.Pass(game, game.state, 'wei', efficient=True, features={'economics': True})
        demand = Demand('wei', 'city', 'henan', 1, 50, 400, 400)
        tiny = replace(offer(demand, net=400), days=21, return_days=5, rations=20)
        self.assertTrue(operation._usable(tiny))
        self.assertFalse(operation._usable(replace(tiny, demand=replace(demand, priority=6, kind='front_reserve'))))

    def test_incremental_forecasts_match_100_dynamic_stock_states_and_reuse_only_unchanged_inputs(self):
        game = self.recovery({'incremental'})
        state = game.state
        city = state.cities['jiangxia']
        memo = {}
        beginning = game.to_dict()
        batch = faction_economy._forecast_batch
        actual = city.grain
        with grain_units.using(state), patch.object(faction_economy, '_forecast_batch', wraps=batch) as calls:
            start = faction_economy.plan(game, state, city.owner, coordinated=True, forecast_memo=memo)
            self.assertEqual(calls.call_count, 1)
            self.assertEqual(set(calls.call_args.args[2]), set(start.cities))
            for i in range(100):
                city.grain = i*113
                compute = faction_economy.plan(game, state, city.owner, coordinated=True, forecast_memo=memo)
                verify = faction_economy.plan(game, state, city.owner, coordinated=True)
                self.assertEqual(compute, verify)
                self.assertLessEqual(set(calls.call_args_list[-2].args[2]), {city.id})
                self.assertEqual(set(calls.call_args.args[2]), set(start.cities))
            city.grain = actual
        self.assertEqual(game.to_dict(), beginning)

    def test_forecast_batch_matches_scalar_across_payment_boundaries(self):
        game = self.recovery({'incremental'})
        state = game.state
        owner = state.cities['jiangxia'].owner
        rng = Random(309134)
        with grain_units.using(state):
            budgets = faction_economy.plan(game, state, owner).budgets
            for horizon in (0, 1, 2, 3, 4, 9, 12):
                for state.day in (1, 11, 21):
                    jobs = {}
                    for key, budget in budgets.items():
                        city = state.cities[key]
                        city.grain = rng.choice((0, 1, 1500, logistics.LIMIT))
                        held = rng.randrange(3000)
                        income = city_economy.monthly_income(game, key, state)
                        jobs[key] = budget, {1: 100, horizon+1: 93}, held, income, {1: 300}
                    expected = {key: faction_economy._forecast(game, state, state.cities[key], row,
                                inbound, held, horizon, income, docks)
                                for key, (row, inbound, held, income, docks) in jobs.items()}
                    core = faction_economy.ai_core
                    with patch.object(core, 'invoke', wraps=core.invoke) as invoke:
                        self.assertEqual(faction_economy._forecast_batch(game, state, jobs, horizon), expected)
                        self.assertEqual(invoke.call_count, int(core.enabled()))
                        self.assertEqual(faction_economy._forecast_batch(game, state, {}, horizon), {})
                        self.assertEqual(invoke.call_count, int(core.enabled()))

    def test_fixed_bills_reprice_shared_personnel_independently_of_cash(self):
        from remake import military_budget
        game = self.recovery()
        state = game.state
        city = next(c for c in state.cities.values() if c.owner == 'wei' and len(c.roster.officer_ids) >= 3)
        ident = next(i for i in city.roster.officer_ids if i != state.extension['leaders']['wei'])
        with game._strategy_routes(), patch.object(military_budget, 'fixed_expenses', wraps=military_budget.fixed_expenses) as price:
            def budget():
                return military_budget.budgets(game, state, 'wei')[city.id]
            before = budget()
            calls = price.call_count
            city.gold += 1
            self.assertEqual(budget()['fixed'], before['fixed'])
            self.assertEqual(price.call_count, calls)
            city.roster.officer_ids.remove(ident)
            after = budget()
            self.assertLess(after['wage_grain'], before['wage_grain'])
            self.assertEqual(price.call_count, calls + 1)
        self.assertEqual(after, military_budget.budgets(game, state, 'wei')[city.id])

    def test_quoted_commitments_recheck_between_orders_and_exclusions(self):
        from remake import strategic_granary as granary
        game = self.recovery()
        state = game.state
        city = state.cities['jiangxia']
        reserved = faction_economy.Commitment('march:17:2', city.owner, city.id, city.id, 100, 3, 1, 3)
        book = faction_economy.Commitments()
        self.assertTrue(book.reserve(reserved, 100))
        with patch.object(faction_economy, 'pending', return_value=book) as read:
            with granary.quote_commitments(state):
                for _ in range(2):
                    self.assertEqual(granary.protection(state, city)['military'], min(100, city.grain))
                granary.protection(state, city, except_id=3)
                self.assertEqual(read.call_count, 2)
            book.release(reserved)
            with granary.quote_commitments(state):
                self.assertEqual(granary.protection(state, city)['military'], 0)
                self.assertEqual(read.call_count, 3)

    def test_repricing_keeps_forecast_fields_and_isolates_batch_buffers(self):
        original = faction_economy.Forecast(120, 2, [(2, 47)], 70, 33, [81, 0], {1: 3},
                                            ((0, 3, 5),), 42, 19, {2: 2}, {3: 4},
                                            [dict(eta=5)], (2, 8), {6: 7})
        self.assertEqual(original.for_plan(), replace(original))
        new = original.for_batch({2: 100})
        self.assertEqual(new, replace(original, risky_receipts={}, conditional_receipts={},
                                      convoy_receipts=[], wharf_receipts={2: 100}))
        for key in ('gaps', 'balances', 'receipts', 'risky_receipts', 'conditional_receipts',
                    'convoy_receipts', 'wharf_receipts'):
            getattr(new, key).clear()
            self.assertTrue(getattr(original, key), key)

    def test_fresh_supply_preserves_blocker_counts_and_order_across_mixed_lanes(self):
        from remake.transport_offer_cache import CityOfferCache
        game = self.recovery()
        state = game.state
        state.phase = 'ai'
        op = transport_candidates.Pass(game, state, 'wei', efficient=True)
        op.city_offers = CityOfferCache()
        demand = Demand('wei', 'city', 'x', 1, 20, 500, 500)
        def page(request):
            op.next_plan()
            plan = SimpleNamespace(budgets=dict.fromkeys('abcd', 1), cities=dict.fromkeys('abcd', 1))
            return [r.source for r in op._city_offer_page([request], plan)]
        visits = []
        def price(batch, plan, *, sources):
            for key in sorted(sources):
                visits.append(key)
                counts = op._reasons(batch[0], key)
                counts[key] += 1
                counts['shared'] += 2
                if key != 'b':
                    yield offer(batch[0], key)
        with patch.object(op, '_city_routes', side_effect=price):
            self.assertEqual(page(demand), ['a', 'c', 'd'])
            op.city_offers.after_order(offer(replace(demand, target='d'), 'a'), True)
            visits.clear()
            self.assertEqual(page(replace(demand)), ['c', 'a', 'd'])
            self.assertEqual(visits, ['a', 'd'])
            self.assertEqual(list(op.failures[demand.key].items()),
                             [('b', 1), ('shared', 8), ('c', 1), ('a', 1), ('d', 1)])
            visits.clear()
            self.assertEqual(page(replace(demand, remaining=400)), ['a', 'c', 'd'])
            self.assertEqual(visits, list('abcd'))

    def test_monthly_schedule_invalidates_season_and_development(self):
        from remake import winter_agriculture
        game = self.recovery(weather_rules_version=23, weather_forecast_version=231)
        state = game.state
        state.month = 5
        city = state.cities['jiangxia']
        with game._strategy_routes(), grain_units.using(state):
            row = faction_economy.plan(game, state, city.owner).budgets[city.id]
            income = city_economy.monthly_income(game, city.id, state)
            memo = {}
            read = lambda: faction_economy._monthly_schedule(game, state, city, row, 9, income, memo)
            original = read()
            city.gold += 1
            self.assertIs(read(), original)
            with patch.object(winter_agriculture, 'planning_enabled', return_value=True), patch.object(
                    winter_agriculture, 'planning_multiplier', return_value=75):
                changed = read()
                self.assertEqual(changed, list(faction_economy._forecast_months(game, state, city, row, 9, income)))
                self.assertNotEqual(changed, original)
            state.extension['city_development']['cities'][city.id]['land'] += 1
            self.assertIsNot(read(), original)

    def test_city_batch_matches_independent_cities_after_a_regional_outlook_changes(self):
        from remake import winter_agriculture as agriculture
        if not faction_economy.ai_core.enabled():
            self.skipTest('Native batch uses Rust')
        game = self.recovery(weather_rules_version=23, weather_forecast_version=231)
        state = game.state
        state.month, state.day = 5, 1
        owner = Counter(c.owner for c in state.cities.values() if c.owner != 'neutral').most_common(1)[0][0]
        with game._strategy_routes(), grain_units.using(state), patch.object(
                agriculture, 'planning_enabled', return_value=True):
            rows = faction_economy.plan(game, state, owner).budgets
            jobs = {key: (row, {}, 0, city_economy.monthly_income(game, key, state), {})
                    for key, row in rows.items()}
            regions = {agriculture.region_for(game, key) for key in jobs}
            self.assertLess(len(regions), len(jobs))
            def read():
                return faction_economy._forecast_batch(game, state, jobs, 9)
            def reference():
                return {key: faction_economy._forecast(game, state, state.cities[key], row,
                            arrivals, held, 9, income, docks)
                        for key, (row, arrivals, held, income, docks) in jobs.items()}
            with patch.object(agriculture, 'planning_multiplier', return_value=100) as projections:
                self.assertEqual(read(), reference())
                projections.reset_mock()
                read()
                self.assertEqual(projections.call_count, 3 * len(regions))
            self.assertGreater(len(regions), 1)
            changed_region = sorted(regions)[0]
            changed_cities = {key for key in jobs if agriculture.region_for(game, key) == changed_region}

            def risk(state, region, date):
                return 75 if region == changed_region else 100

            with patch.object(agriculture, 'planning_multiplier', side_effect=risk):
                with patch.object(faction_economy, '_forecast_months',
                                  wraps=faction_economy._forecast_months) as recalculate:
                    actual = read()
                self.assertCountEqual([call.args[2].id for call in recalculate.call_args_list], changed_cities)
                self.assertEqual(actual, reference())

    def test_same_phase_rust_batch_invalidates_only_changed_city_inputs(self):
        core = faction_economy.ai_core
        if not core.enabled():
            self.skipTest('Native batch uses Rust')
        game = self.recovery({'incremental'})
        state = game.state
        owner = state.cities['jiangxia'].owner
        with grain_units.using(state):
            budgets = faction_economy.plan(game, state, owner).budgets
            jobs = {key: (row, {1: 37}, 0, city_economy.monthly_income(game, key, state), {})
                    for key, row in budgets.items()}
            game._ai_routes = game.catalog.data, {}
            def read():
                return faction_economy._forecast_batch(game, state, jobs, 9)
            with patch.object(core, 'invoke', wraps=core.invoke) as invoke:
                original = read()
                self.assertEqual(len(invoke.call_args.kwargs['cities']), len(jobs))
                self.assertEqual(read(), original)
                self.assertEqual(invoke.call_count, 1)
                row, inbound, held, income, _ = jobs['jiangxia']
                jobs['jiangxia'] = row, {}, held, income, {1: inbound[1]}
                changed = read()
                self.assertEqual(invoke.call_count, 2)
                self.assertEqual(len(invoke.call_args.kwargs['cities']), 1)
                self.assertEqual(changed['jiangxia'], faction_economy._forecast(
                    game, state, state.cities['jiangxia'], row, {}, held, 9, income, {1: 37}))
                changed['jiangxia'].gaps.clear()
                self.assertTrue(read()['jiangxia'].gaps)

    def test_budget_memo_reprices_changed_endpoints_and_returns_independent_rows(self):
        from remake import military_budget
        from remake.transport_offer_cache import CityOfferCache
        game = self.recovery()
        state, owner = game.state, 'wei'
        state.phase = 'ai'
        cache = CityOfferCache()
        with patch.object(military_budget, 'fixed_expenses', wraps=military_budget.fixed_expenses) as bills:
            read = lambda: military_budget.budgets(game, state, owner, memo=cache.budgets)
            first = read()
            self.assertGreater(len(first), 2)
            counted = bills.call_count
            city, dest = list(first)[:2]
            first[city]['stock'] = -1
            self.assertEqual(read()[city]['stock'], state.cities[city].grain)
            self.assertEqual(bills.call_count, counted)
            state.cities[city].gold += 1
            cache.after_order(SimpleNamespace(source=city, target=dest, channel='ordinary'), True)
            revised = read()
            self.assertEqual(bills.call_count, counted+2)
            self.assertEqual(revised, military_budget.budgets(game, state, owner))

    def test_marching_personnel_read_ends_before_repricing_or_relief(self):
        from remake.travel import reading_marches
        game = self.recovery()
        state = game.state
        before = game._march_ids(state)
        marshal = next(i for i in state.officers if i not in before)
        with reading_marches(game, state):
            independent = game._march_ids(state)
            independent.add(marshal)
            with reading_marches(game, state):
                self.assertEqual(game._march_ids(state), before)
        state.extension['travel']['marches'].append(dict(officers=[marshal]))
        with reading_marches(game, state):
            self.assertEqual(game._march_ids(state), before | {marshal})
        # A relief convoy and an army may independently keep the same officer unavailable.
        relief = dict(officers=[marshal], target_march=17)
        state.extension['logistics']['convoys'].append(relief)
        state.extension['travel']['marches'].pop()
        with reading_marches(game, state):
            self.assertEqual(game._march_ids(state), before | {marshal})
        state.extension['logistics']['convoys'].remove(relief)
        with reading_marches(game, state):
            self.assertEqual(game._march_ids(state), before)

    def test_pricing_network_rebuilds_granary_profile_after_season_and_reserve_change(self):
        from remake import granary_planning
        game = self.recovery(strategic_granary_rules_version=3021, weather_rules_version=23,
                             weather_forecast_version=231)
        state = game.state
        state.phase = 'ai'
        plan = faction_economy.plan(game, state, 'wei', granary=True, coordinated=True)
        key = next(iter(plan.cities))
        with patch.object(granary_planning, 'profile', wraps=granary_planning.profile) as price:
            network = granary_planning.Network(game, state, 'wei', plan, quote_only=True)
            self.assertEqual(price.call_count, 0)
            first = network.city_profile(key)
            self.assertIs(network.city_profile(key), first)
            self.assertEqual(price.call_count, 1)
        state.month = 1
        new_plan = faction_economy.plan(game, state, 'wei', granary=True, coordinated=True)
        new_plan.cities[key].reserve += first['target'] + 2000
        expected = granary_planning.profile(game, state, state.cities[key], new_plan.budgets[key], new_plan.cities[key])
        new_window = granary_planning.Network(game, state, 'wei', new_plan, quote_only=True)
        self.assertEqual(new_window.city_profile(key), expected)
        self.assertNotEqual(expected, first)

    def test_bounded_report_eviction_reopens_only_the_reverse_lane(self):
        from remake.transport_offer_cache import CityOfferCache
        game = self.recovery()
        state = game.state
        state.phase = 'ai'
        keys = [k for k, city in state.cities.items() if city.owner == 'wei']
        a, b = keys[:2]
        reports = state.extension['logistics']['reports']
        arrived = dict(source=a, target=b, owner='wei', turn=state.turn,
                       kind='transport_arrived', details={'grain': 1200})
        other = dict(arrived, owner='wu')
        reports[:] = [arrived] + [other.copy() for _ in range(99)]
        plan = faction_economy.plan(game, state, 'wei', granary=True, coordinated=True)
        cache = CityOfferCache()
        cache.refresh(state, 'wei', plan)
        cache.lanes.update({(a,b): 'outgoing', (b,a): 'blocked'})
        self.assertIn(('ordinary', b, a), cache.blocked_pairs)
        reports.append(other.copy())
        reports[:] = reports[-100:]
        cache.refresh(state, 'wei', plan)
        self.assertEqual(cache.lanes, {(a,b): 'outgoing'})
        self.assertNotIn(('ordinary', b, a), cache.blocked_pairs)

    def test_city_economic_results_refresh_receipts_and_endpoints(self):
        from remake.transport_offer_cache import CityOfferCache
        game = self.recovery()
        state = game.state
        state.phase = 'ai'
        cache = CityOfferCache()
        def read():
            return faction_economy.plan(game, state, 'wei', granary=True, coordinated=True,
                budget_memo=cache.budgets, roster_memo=cache.roster_totals, economy_memo=cache.economy_rows)
        def compare():
            result = read()
            reference = faction_economy.plan(game, state, 'wei', granary=True, coordinated=True)
            self.assertEqual(result, reference)
            self.assertEqual(list(result.cities), list(reference.cities))
            return result
        first = compare()
        with (patch.object(faction_economy, 'capacity', wraps=faction_economy.capacity) as measure,
              patch.object(faction_economy.ai_core, 'invoke', wraps=faction_economy.ai_core.invoke) as native):
            self.assertEqual(read(), first)
            self.assertEqual(measure.call_count, 0)
            self.assertFalse(any(c.args[0] == 'city_grain_forecasts' for c in native.call_args_list))
        a, b = list(first.cities)[:2]
        state.cities[a].grain -= 1
        cache.after_order(SimpleNamespace(channel='ordinary', source=a, target=b), True)
        compare()
        cache.after_order(SimpleNamespace(channel='regional'), False)
        self.assertFalse(cache.economy_rows)
        compare()

    def test_shared_source_checks_apply_channel_absences_then_expire_on_replan(self):
        from remake import supply_sources, transport_capacity
        game = self.recovery(capacity=True)
        state = game.state
        state.phase = 'ai'
        city = max((c for c in state.cities.values() if c.owner == 'wei'),
                   key=lambda c: len(c.roster.officer_ids))
        choices = logistics._eligible(game, state, city, absent=(), automatic=True, capacity_checks=True)
        first, second = sorted(choices, key=lambda i: (state.officers[i].troops, logistics._key(i)))[:2]
        policy = dict(reserve_officers=0)
        operation = transport_candidates.Pass(game, state, 'wei', efficient=True)
        operation.sources = supply_sources.SupplySources(game, state, 'wei')
        def choose(absent=(), held=()):
            return operation.sources.lightest(game, state, city, policy, absent, held,
                                               logistics._key, threatened=False)
        with (patch.object(logistics, '_eligible', wraps=logistics._eligible) as scan,
              patch.object(transport_capacity, 'dispatch_blocker',
                           wraps=transport_capacity.dispatch_blocker) as blocker):
            self.assertEqual(choose(), first)
            self.assertEqual(choose(absent={first}), second)
            self.assertEqual(choose(held={first}), second)
            for _ in range(3):
                self.assertIsNone(operation.sources.blocker(state, city))
            self.assertEqual((scan.call_count, blocker.call_count), (1, 1))
            state.extension['officer_actions'][str(first)] = state.turn
            for _ in range(transport_capacity.dispatch_limit(state)):
                transport_capacity.record_dispatch(state, city.id)
            operation.next_plan()
            self.assertIsNone(operation.sources)
            operation.sources = supply_sources.SupplySources(game, state, 'wei')
            self.assertEqual(choose(), second)
            self.assertEqual(operation.sources.blocker(state, city), 'already_dispatched')
            self.assertEqual((scan.call_count, blocker.call_count), (2, 2))

    def test_shared_donors_match_independent_rules_after_source_changes(self):
        from remake import regional_procurement, supply_sources
        game = self.recovery(capacity=True, regional_market_rules_version=301)
        state = game.state
        state.phase = 'ai'
        for _ in range(2):
            plan = faction_economy.plan(game, state, 'wei', coordinated=True)
            sources = supply_sources.SupplySources(game, state, 'wei')
            for reserve in (True, False):
                args = dict(coordinated=True, reserve=reserve)
                self.assertEqual(grain_dispatch._donors(game, state, plan, context=sources, **args),
                                 grain_dispatch._donors(game, state, plan, **args))
            for city in sources.cities.values():
                args = (game, state, 'wei', city, sources.activity, sources.absent_officers, plan, sources.posts)
                self.assertEqual(regional_procurement._entity(*args, automatic=True, coordinated=True, context=sources),
                                 regional_procurement._entity(*args, automatic=True, coordinated=True))
                city.grain = 0
                for ident in city.roster.officer_ids[::2]:
                    state.extension['officer_actions'][str(ident)] = state.turn

    def test_faction_route_book_rechecks_ownership_weather_and_transit(self):
        from remake import supply_sources
        game = self.recovery()
        state = game.state
        state.phase = 'ai'
        weather = {}
        with game._strategy_routes():
            first = supply_sources.route_book(game, state, 'wei', weather)
            key = next(key for key, city in state.cities.items() if city.owner == 'wei')
            state.cities[key].grain += 1
            self.assertIs(first, supply_sources.route_book(game, state, 'wei', weather))
            state.cities[key].owner = 'neutral'
            conquered = supply_sources.route_book(game, state, 'wei', weather)
            self.assertIsNot(first, conquered)
            weather = {}
            changed = supply_sources.route_book(game, state, 'wei', weather)
            self.assertIsNot(changed, conquered)
            with patch.object(supply_sources.historical_campaigns,'transit_allowed',return_value=True):
                self.assertIsNot(changed, supply_sources.route_book(game, state, 'wei', weather))

    def test_recovery_roster_snapshot_expires_after_a_compound_order(self):
        from remake import military_budget
        from remake.transport_offer_cache import CityOfferCache
        game = self.recovery()
        state = game.state
        state.phase = 'ai'
        cache = CityOfferCache()
        def read():
            return military_budget.budgets(game, state, 'wei', memo=cache.budgets,
                                           roster_memo=cache.roster_totals)
        with patch.object(military_budget, '_staffed_budget', wraps=military_budget._staffed_budget) as total:
            initial = read()
            n = len(initial)
            self.assertGreater(n, 2)
            self.assertEqual(read(), initial)
            self.assertEqual(total.call_count, n)
            a, b = list(initial)[:2]
            cache.after_order(SimpleNamespace(channel='ordinary', source=a, target=b), True)
            self.assertEqual(read(), initial)
            self.assertEqual(total.call_count, n+2)
            cache.after_order(SimpleNamespace(channel='relief'), False)
            self.assertEqual(read(), initial)
            self.assertEqual(total.call_count, 2*n+2)

    def test_demand_identity_after_edit_and_ordered_rejection_reuse(self):
        from remake.transport_offer_cache import CityOfferCache

        game = self.recovery()
        state = game.state
        state.phase = 'ai'
        op = transport_candidates.Pass(game, state, 'wei', efficient=True)
        op.city_offers = CityOfferCache()
        sources = sorted(key for key,c in state.cities.items() if c.owner=='wei')[:6]
        target = sources[-1]
        original = Demand('wei', 'city', target, 1, 20, 1000, 1000)
        self.assertIs(original.key, original.key)
        self.assertNotEqual(original.key, replace(original, plan_id='late').key)
        self.assertNotEqual(original.key, replace(original, target=sources[0]).key)
        plan = SimpleNamespace(budgets=dict.fromkeys(sources,1),cities=dict.fromkeys(sources,1))
        visits = []
        def prices(batch, plan, *, sources):
            for d in batch:
                for i, source in enumerate(plan.budgets):
                    if source not in sources:
                        continue
                    visits.append(source)
                    op._reasons(d,source)[('policy','crew','capacity')[i%3]] += 1
                    if i%2:
                        yield offer(d,source)
        with patch.object(op, '_city_routes', side_effect=prices):
            first = list(op._city_offer_page([original],plan))
            reasons = list(op.failures[original.key].items())
            self.assertEqual(reasons, [('policy',2), ('crew',2), ('capacity',2)])
            op.next_plan()
            visits.clear()
            with patch.object(Demand, '__eq__', autospec=True, side_effect=Demand.__eq__) as comparisons:
                same = list(op._city_offer_page([replace(original)],plan))
                self.assertEqual(comparisons.call_count, 1)
            self.assertEqual(visits, [])
            self.assertEqual(first, same)
            self.assertEqual(list(op.failures[original.key].items()), reasons)
            op.next_plan()
            list(op._city_offer_page([replace(original, remaining=300)],plan))
            self.assertEqual(visits, sources)

    def test_recovery_refreshes_changed_supply_lanes_and_keeps_clean_rejections(self):
        from remake.transport_offer_cache import CityOfferCache

        game = self.recovery()
        state = game.state
        state.phase = 'ai'
        operation = transport_candidates.Pass(game, state, 'wei', efficient=True)
        operation.city_offers = CityOfferCache()
        keys = sorted(k for k, city in state.cities.items() if city.owner == 'wei')[:5]
        a, b, c, x, y = keys
        demands = [Demand('wei', 'city', target, 1, 20, 500, 500) for target in (x, y)]
        visits = []
        def plan():
            return SimpleNamespace(budgets=dict.fromkeys(keys, 1), cities=dict.fromkeys(keys, 1))
        def price(batch, budget, *, sources):
            for d in batch:
                for source in sources:
                    visits.append((source, d.target))
                    if source == c:
                        operation._reasons(d, source)['source_safety'] += 1
                    else:
                        yield offer(d, source)
        with patch.object(operation, '_city_routes', side_effect=price):
            first = list(operation._city_offer_page(demands, plan()))
            self.assertEqual(len(visits), 10)
            visits.clear()
            operation.city_offers.after_order(offer(demands[0], a), True)
            operation.next_plan()
            second = list(operation._city_offer_page(demands, plan()))
            self.assertCountEqual(visits, [(k, x) for k in keys] + [(a, y), (x, y)])
            self.assertCountEqual(first, second)
            self.assertEqual(operation.failures[demands[1].key]['source_safety'], 1)
            visits.clear()
            # A changed forecast outside the order endpoints and a changed
            # demand deadline each invalidate their own dependent lanes.
            revised = plan()
            revised.cities[b] = 2
            operation.next_plan()
            list(operation._city_offer_page([replace(demands[0], deadline=30), demands[1]], revised))
            self.assertCountEqual(visits, [(k, x) for k in keys] + [(b, y)])
            visits.clear()
            operation.city_offers.after_order(offer(demands[0], a), False)
            operation.next_plan()
            list(operation._city_offer_page(demands, plan()))
            self.assertEqual(len(visits), 10)

    def test_recovery_run_is_deterministic_with_incremental_mode_and_readonly_observer(self):
        original = self.recovery(set(coordination.FEATURES)-{'incremental'}, strategic_granary_rules_version=302,
                                 weather_rules_version=23, weather_forecast_version=231)
        incremental = self.recovery(strategic_granary_rules_version=302,
                                    weather_rules_version=23, weather_forecast_version=231)
        for _ in range(3):
            original.command('observe_turn', {}, original.revision)
            with coordination.observing(lambda *_: None):
                incremental.command('observe_turn', {}, incremental.revision)
            expected, observed = original.to_dict(), incremental.to_dict()
            expected['extension'][coordination.POOL]['features']['incremental'] = True
            self.assertEqual(expected, observed)
        for compact in (False, True):
            save = incremental.export_save(compact=compact)
            for backend in ('python', 'rust'):
                with using_backend('auto'):
                    if backend == 'rust' and backend_status()['engine'] != 'rust':
                        continue
                with using_backend(backend):
                    restored = Headless(incremental.catalog, record_journal=False)
                    restored.load_save(save, 0)
                    self.assertEqual(restored.export_save(compact=compact), save)

    def test_consumption_candidate_preserves_older_saves_and_has_a_separate_meal_switch(self):
        old = self.recovery()
        new = self.game(version=coordination.CONSUMPTION, capacity=True,
                        strategic_granary_rules_version=302, regional_market_rules_version=301,
                        transshipment_rules_version=304, weather_rules_version=23,
                        weather_forecast_version=231, transport_emergency_rules_version=222)
        self.assertNotIn('meal_priority', old.state.extension[coordination.POOL]['features'])
        self.assertTrue(coordination.feature(new.state, 'meal_priority'))
        self.assertTrue(coordination.feature(new.state, 'route_reuse'))
        new.command('observe_turn', {}, new.revision)
        for engine in (old, new):
            for compact in (False, True):
                saved = engine.export_save(compact=compact)
                with using_backend('auto'):
                    backends = ('python', 'rust') if backend_status()['engine'] == 'rust' else ('python',)
                for backend in backends:
                    with using_backend(backend):
                        restored = Headless(engine.catalog, record_journal=False)
                        restored.load_save(saved, 0)
                        self.assertEqual(restored.export_save(compact=compact), saved)
        with self.assertRaises(GameError):
            self.recovery(**{coordination.OPTIONS: {'features': {'meal_priority': True}}})

    def test_actual_meal_ledger_is_exhaustive_and_read_only(self):
        unobserved = self.game(version=coordination.CONSUMPTION)
        observed = self.game(version=coordination.CONSUMPTION)
        rows = []
        for turn in range(1, 4):
            unobserved.command('observe_turn', {}, unobserved.revision)
            with logistics_strategy.observing(lambda kind, row: rows.append((kind, row))):
                observed.command('observe_turn', {}, observed.revision)
            self.assertEqual(observed.export_save(), unobserved.export_save())
            posted = [row for kind, row in rows if kind == 'city_meal_settled' and row['settlement_tick'] == turn*10]
            owners = {(row['owner'], row['city']) for row in posted}
            self.assertTrue(owners)
            self.assertEqual(len(owners), len(posted))
            for row in posted:
                self.assertEqual(row['resident_due'] + row['garrison_due'], row['required_grain'])
                self.assertEqual(row['grain_before_settlement'] - row['grain_after_settlement'], row['paid_grain'])
                self.assertEqual(row['required_grain'] - row['paid_grain'], row['missing_grain'])

    def test_near_term_meal_priority_respects_the_actual_debit_boundary(self):
        demand = Demand('wei', 'city', 'henan', 0, 80, 900, 900, original=10,
                        installments=((20, 400), (30, 200), (60, 300)))
        self.assertFalse(coordination._defer_city_quote(offer(demand, tick=29), 0))
        self.assertTrue(coordination._defer_city_quote(offer(demand, tick=30), 0))
        self.assertFalse(coordination._defer_city_quote(offer(demand, tick=30), 30))
        local = replace(offer(demand), mode=None)
        self.assertFalse(coordination._defer_city_quote(local, 0))
        army = offer(replace(demand, kind='march', target=4), tick=31)
        self.assertFalse(coordination._defer_city_quote(army, 0))

    def test_cargo_quote_profiles_share_daily_weights_and_preserve_each_remainder(self):
        profiles = {}
        parts = [('plain', 2500), ('river_upstream', 2500)]
        loads = (1, 981, 3010, 34999)
        weights = tuple(logistics_rules.weight(parts, day, 1, rates=logistics_rules.CARGO_GRAIN_LOSS_BPS)
                        for day in range(1, 5))
        expected = [logistics_rules._apply_weights(load, 200_000, weights) for load in loads]
        with (logistics_rules.reuse_cargo_profiles(profiles),
              patch.object(logistics_rules, '_daily_cargo_weights', wraps=logistics_rules._daily_cargo_weights) as compute):
            actual = [logistics_rules.estimate_cargo(load, parts, 4, start=1, remainder=200_000)
                      for load in loads]
            self.assertEqual(actual, expected)
            self.assertEqual(compute.call_count, 1)
            logistics_rules.estimate_cargo(loads[-1], list(reversed(parts)), 4, start=1)
            self.assertEqual(compute.call_count, 2)

    def test_segment_integrals_match_scalar_daily_exposure(self):
        parts = (('sea', 390), ('embark', 1600), ('plain', 10), ('river_still', 3500))
        for shape in (parts, parts[::-1], (), (('mountain', 7000),)):
            for start in range(8):
                for days in range(7):
                    expected = tuple(logistics_rules.weight(shape, day, 1, rates=logistics_rules.CARGO_GRAIN_LOSS_BPS)
                                     for day in range(start, start + days))
                    self.assertEqual(logistics_rules._daily_cargo_weights(shape, start, days), expected)

    def test_actual_march_refills_keep_player_orders_and_protect_ai_city_meals(self):
        from browser_resupply_fixture import resupply_catalog

        for player_controls_march, has_booking in ((True, False), (False, False), (False, True)):
            with self.subTest(player=player_controls_march, booked=has_booking):
                engine = Headless(resupply_catalog(), record_journal=False)
                with logistics_strategy.experiment(4, army=True, recovery=True, candidate={'occupation': True,
                                                     'after_six': 60, 'no_source': 55}):
                    engine.command('new', dict(faction='shu', seed=2026, **{coordination.FIELD: 30412}), 0)
                engine.command('set_domestic', dict(faction='shu', civil=None), engine.revision)
                state = engine.state
                source, city, target = (state.cities[key] for key in ('nanyang', 'nanjun', 'bajun'))
                city.grain = 3000
                ident = source.roster.officer_ids[1]
                budget = dict(minimum_export_floor=0, safety_reserve=0, next_installment=0, reserved_grain=0)
                with grain_units.using(state):
                    engine._queue_march(state, source, target, [ident], 'transfer', 'land',
                                        staging_budgets={city.id: budget} if has_booking else None)
                    unit, = state.extension['travel']['marches']
                    state.player = 'shu' if player_controls_march else 'observer'
                    march_supply.advance_unit(engine, state, unit, unit, absolute_tick=10)
                    self.assertEqual(march_supply.current_city(unit), city.id)
                    floor = {}
                    staging_supply.refill_budget(engine, state, city, unit['id'], 10, city.grain, floor,
                                                 next_calendar=True)
                    reserved = staging_supply.held(state, city.id)
                    city.grain = floor[city.id] + reserved
                    opening = city.grain
                    events = []
                    with logistics_strategy.observing(lambda kind, row: events.append((kind, row))):
                        march_supply.advance_unit(engine, state, unit, unit, absolute_tick=11)
                    row = next(row for kind, row in events if kind == 'unit_meal_settled')
                    refill = row['refill']
                    self.assertIsNotNone(refill)
                    received = refill['actual_received_grain']
                    self.assertEqual(opening - city.grain, received)
                    if player_controls_march:
                        self.assertGreater(received, 0)
                        self.assertEqual(refill['city_essential_rations'], 0)
                    elif has_booking:
                        self.assertGreater(received, 0)
                        self.assertLessEqual(received, reserved)
                    else:
                        self.assertEqual(received, 0)
                        self.assertTrue(row['hunger_day'])
                    if not player_controls_march:
                        self.assertGreaterEqual(city.grain, floor[city.id])

    def test_late_calendar_and_partially_used_commitment_use_real_warehouse_space(self):
        game = self.game(version=coordination.CONSUMPTION)
        state = game.state
        state.day, state.month = 21, 12
        city = state.cities['jiangxia']
        current, later = {}, {}
        with grain_units.using(state), patch.object(city_economy, 'monthly_income', return_value={'reserves': 3000}) as income:
            staging_supply.refill_budget(game, state, city, 21, 4, city.grain, current)
            staging_supply.refill_budget(game, state, city, 21, 4, city.grain, later, next_calendar=True)
        income.assert_called_once_with(game, city.id, state, date=(state.year+1, 1))
        self.assertGreater(later[city.id], current[city.id])
        path = ['nanyang', city.id, 'jiangling', city.id, 'bajun']
        unit = dict(id=21, owner=city.owner, status='outbound', departure_turn=1, quote={'path': path},
                    supply=dict(route_days=4, clock_tick=4, retreat_requested=False))
        state.extension['travel']['marches'].append(unit)
        own = dict(city=city.id, owner=city.owner, army=21, turn=1, route_day=4, path=path, reserved=200, expires=7)
        other = dict(own, route_day=10, reserved=100, expires=13)
        state.extension[staging_supply.FIELD] = [own, other]
        staging_supply.settle(state, unit, city.id, 37, 5, keep_undrawn=True)
        self.assertEqual((own['reserved'], other['reserved']), (163, 100))
        staging_supply.settle(state, unit, city.id, 0, 5, keep_undrawn=True)
        self.assertEqual(staging_supply.held(state, city.id), 263)
        unit['supply']['clock_tick'] = 7
        self.assertEqual(staging_supply.held(state, city.id), 100)
        city.owner = 'neutral'
        staging_supply.synchronize(state)
        self.assertNotIn(staging_supply.FIELD, state.extension)

    def test_funded_wait_keeps_a_legal_rendezvous_before_the_first_unfunded_day(self):
        from browser_resupply_fixture import resupply_catalog

        engine = Headless(resupply_catalog(), record_journal=False)
        engine.command('new', dict(faction='shu', seed=2026, **{coordination.FIELD: 30412}), 0)
        state = engine.state
        source, city, target = (state.cities[key] for key in ('nanyang', 'nanjun', 'bajun'))
        ident = source.roster.officer_ids[1]
        city.grain = 3000
        with grain_units.using(state):
            engine._queue_march(state, source, target, [ident], 'transfer', 'land')
            unit, = state.extension['travel']['marches']
            march_supply.advance_unit(engine, state, unit, unit, absolute_tick=10)
            self.assertEqual(march_supply.current_city(unit), city.id)
            book = unit['supply']
            ration_units = march_supply.ration_units(state, unit['officers'])
            carried = logistics_rules.ceil_div(12*ration_units*logistics_rules.RATION_SCALE,
                                               march_supply.book_denominator(book))
            march_supply.receive(book, carried, 'city', city.id, state.turn)
            city.grain = 0
            manual = army_relief.requirement(engine, state, unit)
            state.player = 'observer'
            before = engine.to_dict()
            planner = army_relief.Planner(engine, state, source.owner, coordinated=True)
            self.assertEqual(before, engine.to_dict())
            need = planner.demands[unit['id']]
            self.assertTrue(need.urgent and need.stopped)
            self.assertEqual(manual.deadline, 10)
            self.assertEqual(need.deadline, 23)
            [window] = planner.windows[unit['id']]
            self.assertEqual((window.city, window.start, window.end), (city.id, 10, 23))
            # Same march and route, but the next planning pass must see a
            # receipt on the army's actual ration ledger.
            paid = min(source.grain, need.required)
            self.assertGreater(paid, 0)
            source.grain -= paid
            march_supply.receive(book, paid, 'convoy', 1, state.turn)
            revised = army_relief.Planner(engine, state, source.owner, coordinated=True)
            self.assertEqual(revised.demands[unit['id']].required, need.required - paid)

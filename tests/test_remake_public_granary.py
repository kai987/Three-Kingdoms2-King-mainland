"""Capacity v1 with live orders, paid actors, arrivals and save round trips."""
from copy import deepcopy
from unittest.mock import patch

from test_remake_road_disasters import DisasterFixture
from remake import command_books, facilities, faction_economy, logistics, public_granary as pg
from remake.errors import GameError


class PublicGranary(DisasterFixture):
    def start(self):
        self.open(44675, version=None, public_granary_version=1)
        game = self.session.game
        return game, game.state

    def test_legacy_and_zero_are_identical_and_cannot_build(self):
        self.open(version=None)
        s = self.session
        before = s.export_save()
        self.open(version=None, public_granary_version=0)
        self.assertNotIn(pg.POOL, s.game.state.extension)
        self.assertEqual(s.export_save(), before)
        for version in (True, '1', -1, 2):
            with self.assertRaises(GameError):
                self.open(version=None, public_granary_version=version)
        with self.assertRaises(GameError):
            s.command('expand_granary', dict(city='shujun', actor=924), s.revision)
        self.assertEqual(s.export_save(), before)
        self.reload(True)

    def test_real_size_times_town_table_and_one_seat_pass_per_view(self):
        game, state = self.start()
        seats = pg.headquarters(game, state)
        limits = []
        for key in ('zitong', 'hanzhong', 'shujun'):
            city = state.cities[key]
            for town in (1, 2, 3):
                limits.append(pg.capacity(game, state, city, {}, town=town))
        self.assertEqual(limits, [80000, 100000, 120000, 140000, 170000, 220000, 240000, 280000, 320000])
        self.assertEqual(seats['liu_yan'], 'shujun')
        with patch.object(pg, 'headquarters', wraps=pg.headquarters) as find:
            view = facilities.view(game, state)
        self.assertEqual(find.call_count, 1)
        self.assertEqual(view['cities']['shujun']['granary']['capacity'], 480000)
        self.assertEqual(view['cities']['zitong']['granary']['capacity'], 80000)

    def test_build_charge_exactly_once_invalidate_quotes_and_round_trip(self):
        game, state = self.start()
        s = self.session
        payload = dict(city='shujun', actor=924)
        city = state.cities['shujun']
        start = (city.gold, city.grain, command_books.remaining(state, city.owner))
        revision = s.revision
        with patch.object(command_books, 'spend', wraps=command_books.spend) as spent:
            v = s.command('expand_granary', payload, revision)
        self.assertEqual(spent.call_count, 1)
        offer = v['catalog']['facilities']['cities']['shujun']['granary']
        self.assertEqual((offer['level'], offer['capacity'], offer['gold']), (1, 560000, 800))
        current = s.game.state
        saved = s.export_save()
        now = current.cities['shujun']
        self.assertEqual((start[0]-now.gold, start[1]-now.grain,
                          start[2]-command_books.remaining(current, now.owner)), (400, 0, 1))
        for rev, data in ((revision, payload), (s.revision, dict(payload, actor=240)), (s.revision, dict(payload, gold=0))):
            with self.assertRaises(GameError):
                s.command('expand_granary', data, rev)
        self.assertEqual(saved, s.export_save())
        self.reload(True)
        self.reload()

    def test_three_in_one_turn_with_distinct_actors_then_max_and_insufficient_gold(self):
        game, state = self.start()
        city = state.cities['hanzhong']
        actors = facilities.view(game, state)['cities'][city.id]['eligible_actors']
        city.gold = 399
        def order(index):
            return facilities.expand_granary(game, state, dict(city=city.id, actor=actors[index]), city.owner)
        with self.assertRaises(GameError):
            order(0)
        self.assertEqual(city.gold, 399)
        city.gold = 3000
        for index, (limit, gold) in enumerate(((212500, 2600), (255000, 1800), (297500, 600))):
            order(index)
            self.assertEqual((pg.capacity(game, state, city), city.gold), (limit, gold))
        with self.assertRaises(GameError):
            order(3)
        self.assertEqual(city.gold, 600)
        self.assertIsNone(pg.quote(game, state, city)['next_capacity'])

    def test_new_base_and_annex_survive_transfer_without_destroying_grain(self):
        game, state = self.start()
        city = state.cities['shujun']
        state.extension[pg.POOL]['levels'][city.id] = 1
        city.grain = 550000
        city.owner = state.cities['henan'].owner
        pg.reconcile(game, state)
        pg.validate(game, state)
        seats = pg.headquarters(game, state)
        self.assertNotEqual(seats['liu_yan'], city.id)
        self.assertEqual(seats[city.owner], 'henan')
        offer = pg.quote(game, state, city, seats)
        self.assertEqual((offer['capacity'], offer['free'], offer['over']), (400000, 0, 150000))
        self.assertEqual(pg.credit_crop(game, state, city, 77, seats), 0)
        self.assertEqual(city.grain, 550000)
        city.grain = 399997
        self.assertEqual(pg.credit_crop(game, state, city, 7, seats), 3)
        pg.reconcile(game, state)
        self.assertEqual(state.extension[pg.POOL]['carry'], {})
        self.assertEqual(pg.quote(game, state, city)['uncollected'], 81)

    def test_market_and_convoy_share_last_slot_and_rejected_buy_costs_nothing(self):
        game, state = self.start()
        city = state.cities['shujun']
        city.grain = pg.capacity(game, state, city)-1
        cargo = dict(gold=0, grain=1, reserves=0, treasure=0)
        convoy = dict(cargo=cargo, officers=[], journeys=[dict(supply=dict(remaining=1))])
        self.assertIsNone(logistics._receiving_blocker(game, state, convoy, city, returning=False))
        self.assertEqual(logistics._receiving_blocker(game, state, convoy, city, returning=True), 'resource_full')
        self.assertEqual(facilities._trade_quote(game, state, city, 3, 'buy')['max_batches'], 0)
        before = self.session.export_save()
        with self.assertRaises(GameError):
            facilities.trade(game, state, dict(city=city.id, actor=924, direction='buy', batches=1), city.owner)
        self.assertEqual(before, self.session.export_save())
        facilities.settle_harvest(game, state, {city.id: 25})
        self.assertEqual(city.grain, 480000)
        self.assertEqual(pg.quote(game, state, city)['uncollected'], 24)
        self.assertEqual(state.extension['events']['items'][-1]['details']['bonuses'], [1])
        self.assertEqual(logistics._receiving_blocker(game, state, convoy, city, returning=False), 'resource_full')
        facilities.expand_granary(game, state, dict(city=city.id, actor=924), city.owner)
        self.assertGreater(facilities._trade_quote(game, state, city, 3, 'buy')['max_batches'], 0)
        self.assertIsNone(logistics._receiving_blocker(game, state, convoy, city, returning=True))

    def test_monthly_income_applied_once_views_and_reloads_do_not_collect_again(self):
        game, state = self.start()
        self.advance()
        self.advance()
        city = state.cities['shujun']
        city.grain = pg.capacity(game, state, city)
        with patch.object(pg, 'credit_crop', wraps=pg.credit_crop) as credit:
            self.advance()
        awards = [call.args[3] for call in credit.call_args_list if call.args[2].id == city.id]
        self.assertTrue(awards and awards[0] > 0)
        self.assertEqual(len(awards), 1)  # No earned domestic bonus on an unattended month.
        self.assertEqual(pg.quote(game, state, city)['uncollected'], sum(awards))
        self.assertLess(city.grain, 480000)
        self.session.view()
        self.reload(True)
        self.assertEqual(self.session.game.state.extension[pg.POOL]['uncollected'][city.id], sum(awards))

    def test_projected_receipts_preserve_excess_and_obey_limit(self):
        _, balances, _ = faction_economy.balance(130, [(50, 5, 20), (0, 35, 2), (30, 2, 20)],
                                                 before_meals={1: 9}, limit=100)
        self.assertEqual(balances, [125, 92, 100])
        game, state = self.start()
        plan = faction_economy.plan(game, state, 'liu_yan')
        for key, forecast in plan.cities.items():
            city = state.cities[key]
            self.assertEqual(forecast.storage_limit, pg.capacity(game, state, city))
            self.assertEqual(forecast.for_plan().storage_limit, forecast.storage_limit)

    def test_cached_projections_reprice_after_annex_without_a_stock_change(self):
        game, state = self.start()
        city = state.cities['shujun']
        memo = {}
        def forecast():
            plan = faction_economy.plan(game, state, city.owner, coordinated=True, forecast_memo=memo)
            return plan.cities[city.id].storage_limit
        self.assertEqual(forecast(), 480000)
        with patch.object(pg, 'headquarters', wraps=pg.headquarters) as find:
            facilities.expand_granary(game, state, dict(city=city.id, actor=924), city.owner)
            self.assertEqual(forecast(), 560000)
        self.assertEqual(find.call_count, 1)
        self.assertEqual(forecast(), 560000)

    def test_auto_development_respects_budget_and_turn_guard(self):
        game, state = self.start()
        city = state.cities['shujun']
        city.grain = 475000
        policy = state.extension['facilities']['factions'][city.owner]
        policy.update(enabled=True, auto_develop=True, auto_trade=False, auto_equip=False,
                      auto_treat=False, auto_prevent=False, auto_study=False, gold_budget=400)
        before = city.gold
        results = facilities.auto_turn(game, state, city.owner)
        self.assertEqual([r['city'] for r in results if r.get('kind') == 'expand_granary'], [city.id])
        self.assertEqual(city.gold, before-400)
        self.assertEqual(facilities.auto_turn(game, state, city.owner), [])
        self.assertEqual(city.gold, before-400)

    def test_reject_forged_capacity_level_and_carry(self):
        game, state = self.start()
        pool = state.extension[pg.POOL]
        for update in (dict(capacity=900000), dict(levels={'shujun': True}), dict(levels={'shujun': 4}),
                       dict(carry={'shujun': 1}), dict(uncollected={'fake': 10}), dict(version=True)):
            state.extension[pg.POOL] = dict(deepcopy(pool), **update)
            with self.assertRaises(ValueError):
                pg.validate(game, state)
        state.extension[pg.POOL] = pool
        state.cities['shujun'].grain = 480001
        with self.assertRaises(ValueError):
            pg.validate(game, state)

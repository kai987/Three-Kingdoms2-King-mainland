"""Ordinary-army only, dated public budgets and real command compatibility."""
from copy import copy, deepcopy
from fractions import Fraction
from math import ceil
from unittest import TestCase
from unittest.mock import patch

from test_remake_winter_weather import Headless, ROOT

from remake import army_ration_budget as budget, army_relief, grain_units, logistics_strategy
from remake import march_preview, march_supply, route_hazards, staging_supply, winter_climate
from remake import winter_forecast, winter_travel, winter_weather
from remake.campaign import Catalog
from remake.errors import GameError


class ArmyRationBudget(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT/'game/data/campaigns/208-10.json')

    def campaign(self, version=306, *, player='wu', weather=True):
        flags = {} if version is None else {budget.FIELD: version}
        if weather:
            flags.update(weather_rules_version=23, weather_forecast_version=231)
        game = Headless(self.catalog, record_journal=False)
        game.command('new', dict(faction=player, seed=2026, **flags), 0)
        return game

    def test_opt_in_validation_and_old_format(self):
        self.assertEqual(self.campaign(None).to_dict(), self.campaign(0).to_dict())
        for invalid in (True, 3053, '306', None):
            game = self.campaign(None)
            original = game.to_dict()
            if invalid is None:
                with self.assertRaises(GameError):
                    game.command('new', dict(faction='wu', seed=2026, **{budget.FIELD: None}), game.revision)
            else:
                with self.assertRaises(GameError):
                    self.campaign(invalid)
            self.assertEqual(game.to_dict(), original)

        game = self.campaign(weather=False)
        state = game.state
        quote = game._travel_path(state, 'poyang', 'xindu', 'wu', 'land')
        actor = state.cities['poyang'].roster.officer_ids[0]
        self.assertIsNone(budget.segment(game, state, quote, 'wu'))
        with grain_units.using(state):
            self.assertEqual(march_supply.estimate(state, [actor], quote, game=game),
                             march_supply.estimate(state, [actor], quote, game=game, ordinary=True))

    def test_published_tick_first_meal_and_no_double_offset(self):
        game = self.campaign()
        state = game.state
        raw = next(raw for raw in game._known_routes(state)
                   if raw['mode']=='land' and 'liaodong' in {
                       game.catalog.climate.cities[key]['climate_region_id'] for key in (raw['from'], raw['to'])})
        a, b = raw['from'], raw['to']
        quote = game._quote([a, b], [route_hazards.evaluate_leg(game.catalog.data, raw, a, b, 12)])
        for day in range(1, 94):
            winter_weather.advance(game, state, day)
            if day not in (10, 11, 30, 31, 90, 91, 93):
                continue
            for offset in (0, 1, 12):
                published_view = copy(state)
                published_view.year, published_view.month, published_view.day = winter_weather.date_at(
                    game.catalog.data, day)
                projected = winter_forecast.estimate(game, published_view, quote,
                                                    start_in=offset, conservative=True)
                saved = deepcopy(state.extension[winter_weather.POOL])
                rng = state.rng.state
                actual = budget.segment(game, state, quote, state.cities[a].owner, first_meal=day+offset)
                self.assertIsNotNone(actual)
                self.assertEqual((actual.published, actual.first_meal), (day, day+offset))
                expected = max(actual.basic, min(projected['total_ration_weight'], actual.basic+100000))
                self.assertEqual(actual.weight, expected)
                self.assertEqual(saved, state.extension[winter_weather.POOL])
                self.assertEqual(rng, state.rng.state)
                if actual.cumulative:
                    self.assertEqual(len(actual.cumulative), projected['expected_arrival_days'])
                    self.assertEqual(actual.cumulative[-1], projected['total_ration_weight'])
        fallback = budget.segment(game, state, quote, state.cities[a].owner, first_meal=90)
        self.assertEqual((fallback.reason, fallback.weight), ('future_weather', fallback.basic))

    def test_credit_dated_shortage_and_inventory_cap(self):
        duty = budget.Segment(0, 100, 'stop', 11, 10, 3, 280000, 370002, 'seasonal_tail',
                              (110001, 250002, 370002))
        units, divisor, funds = 115, 5000000, 7 * 5000000 + 12345
        required = ceil(Fraction(units*370002-funds, divisor))
        self.assertEqual(duty.need(units, divisor, funds), required)
        self.assertEqual(duty.deadline(None, None, None, units, funds), 13)
        self.assertEqual(duty.load(units, divisor, 0, funds), 0)
        self.assertEqual(duty.load(units, divisor, 1, funds), 1)
        self.assertGreater(duty.need(units+100, divisor, funds), required)

    def test_transfer_preview_real_debit_and_resume_both_formats(self):
        game = self.campaign()
        state = game.state
        source, destination = state.cities['poyang'], state.cities['xindu']
        officer = source.roster.officer_ids[0]
        quote = game._travel_path(state, source.id, destination.id, 'wu', 'land')
        before = game.to_dict()
        with grain_units.using(state), patch.object(winter_forecast, 'ration_profile',
                                                   wraps=winter_forecast.ration_profile) as calls:
            logistics = march_preview.preview_transfer(game, state, source.id, destination.id, [officer],
                                                       'land', game.revision)['primary']['logistics']
            count = len(quote['routes'])
            self.assertLessEqual(calls.call_count, count)
        self.assertEqual(game.to_dict(), before)
        game.command('transfer', dict(source=source.id, target=destination.id, officers=[officer],
                                      route_mode='land'), game.revision)
        marched = game.state.extension['travel']['marches'][0]
        loaded = marched['supply']['loaded']
        self.assertEqual(loaded, logistics['initial_grain'])
        self.assertEqual(source.grain-game.state.cities[source.id].grain, loaded)
        for compact in (False, True):
            with self.subTest(compact=compact):
                replay = Headless(game.catalog, record_journal=False)
                replay.load_save(game.export_save(compact=compact), 0)
                replay.command('end_turn', {}, replay.revision)
                expected = Headless(game.catalog, record_journal=False)
                expected.load_save(game.export_save(), 0)
                expected.command('end_turn', {}, expected.revision)
                self.assertEqual(replay.to_dict(), expected.to_dict())
                self.assertEqual(replay.state.extension[budget.FIELD], 306)

    def test_march_and_convoy_quotes_stay_separate_in_ai212(self):
        with logistics_strategy.experiment(4, army=True, recovery=True,
                                           candidate=dict(after_six=60, no_source=55, occupation=True)):
            game = self.campaign(player='observer')
        state = game.state
        self.assertEqual(state.extension[logistics_strategy.FIELD], 212)
        source = state.cities['poyang']
        officer = source.roster.officer_ids[0]
        quote = game._travel_path(state, 'poyang', 'xindu', 'wu', 'land')
        with grain_units.using(state):
            convoy = march_supply.estimate(state, [officer], quote, game=game)
            with patch.object(winter_forecast, 'ration_profile', wraps=winter_forecast.ration_profile) as calls:
                military = march_supply.estimate(state, [officer], quote, game=game, ordinary=True)
                self.assertEqual(calls.call_count, 1)
                self.assertEqual(march_supply.estimate(state, [officer], quote, game=game), convoy)
                self.assertEqual(calls.call_count, 1)
            self.assertGreaterEqual(military, convoy)
        with logistics_strategy.experiment(4, army=True, recovery=True):
            with patch.object(budget, 'segment', wraps=budget.segment) as calls:
                game.command('observe_turn', {}, game.revision)
            self.assertTrue(any(call.args[2]['routes'] for call in calls.call_args_list))
            self.assertEqual(game.state.turn, 2)

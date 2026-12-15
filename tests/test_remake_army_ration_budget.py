"""Ordinary-army only, dated public budgets and real command compatibility."""
from copy import copy, deepcopy
from fractions import Fraction
import gzip
from hashlib import sha256
import json
from math import ceil
from unittest import TestCase
from unittest.mock import patch

from test_remake_winter_weather import Headless, ROOT

from remake import army_ration_budget as budget, army_relief, grain_units, logistics_strategy
from remake import march_preview, march_supply, route_hazards, staging_supply, winter_climate
from remake import winter_forecast, winter_travel, winter_weather
from remake.campaign import Catalog, digest
from remake.errors import GameError
from remake.session import CampaignSession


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

    def test_one_link_price_is_shared_across_paths_only_at_same_date_and_weather(self):
        from node_refill_affordability_fixture import arm, opening, route, FAR, RELAY, TARGET

        game = arm(opening(through=True), 306, 3062)
        state = game.state
        state.phase = 'ai'
        full = route(game, FAR)
        tail = game._quote(full['path'][1:], full['routes'][1:])
        position = full['routes'][0]['days'] * winter_travel.QUANTA
        first = state.extension[winter_weather.POOL]['tick'] + 1

        def read(path=full, start=position, day=first):
            return budget.segment(game, state, path, 'shu', position=start, first_meal=day)

        original = read()
        relative = read(tail, 0)
        self.assertEqual(original.city, TARGET)
        self.assertEqual(original.stop - position, relative.stop)
        self.assertEqual(original.weight, relative.weight)
        with game._strategy_routes(), patch.object(budget, '_quote_segment', wraps=budget._quote_segment) as prices:
            with winter_travel.candidate_quotes(game, state):
                self.assertEqual(read(), original)
                self.assertEqual(read(tail, 0), relative)
                self.assertEqual(prices.call_count, 1)
                self.assertEqual(read(day=first+1).first_meal, first+1)
                self.assertEqual(prices.call_count, 2)
                # A position inside the leg cannot use the whole-link rate.
                part = read(start=position + winter_travel.QUANTA)
                self.assertEqual(part.stop, original.stop)
                self.assertLess(part.basic, original.basic)
            with patch.object(state.cities[TARGET], 'owner', 'wei'), \
                 patch.object(budget, 'transit_allowed', return_value=False):
                self.assertIsNone(read())
                self.assertEqual(read(start=0).city, RELAY)
            region = state.extension[winter_weather.POOL]['regions']['liaodong']
            region.update(depth=0, severity=0)
            with winter_travel.candidate_quotes(game, state):
                clear = read()
                self.assertNotEqual(clear.basic, original.basic)
            self.assertEqual(clear, read())

    def test_reinforcement_group_reprices_each_army_and_discards_route_after_error(self):
        from node_refill_affordability_fixture import FAR, RELAY, SOURCE, arm, opening, route
        from remake import node_refill

        with logistics_strategy.experiment(4, army=True, recovery=True,
                candidate=dict(occupation=True, after_six=60, no_source=55)):
            game = arm(opening(through=True), 306, 3062)
        state = game.state
        state.phase = 'ai'
        origin = state.cities[SOURCE]
        relay = state.cities[RELAY]
        ids = origin.roster.officer_ids[:2]
        self.assertEqual(len(ids), 2)
        quotes = route(game, FAR)
        floors = {name: dict(minimum_export_floor=0, safety_reserve=0, next_installment=0,
                             reserved_grain=0) for name in quotes['path'][1:-1]}
        relay.grain = 10000

        def assess(group):
            return staging_supply.assess(game, state, origin, group, quotes, floors)

        with grain_units.using(state), game._strategy_routes():
            small, large = assess(ids[:1]), assess(ids)
            self.assertNotEqual(small, large)
            self.assertTrue(large[1] and large[1][0]['reserved'])
            before = game.to_dict()
            with patch.object(budget, 'segment', wraps=budget.segment) as visits, patch.object(
                    node_refill.Protection, 'allowance', autospec=True,
                    side_effect=node_refill.Protection.allowance) as funds:
                with self.assertRaisesRegex(RuntimeError, 'interrupt'), staging_supply.comparing_columns(game, state):
                    self.assertEqual(assess(ids[:1]), small)
                    n, payments = visits.call_count, funds.call_count
                    self.assertGreater(n, 1)
                    self.assertGreater(payments, 0)
                    self.assertEqual(assess(ids), large)
                    self.assertEqual(visits.call_count, n)
                    self.assertEqual(funds.call_count, 2*payments)
                    raise RuntimeError('interrupt')
                self.assertIsNone(staging_supply._alternatives.get())
                self.assertEqual(game.to_dict(), before)
                # A following read at the same tick must recheck funds and snow.
                relay.grain = 0
                state.extension[winter_weather.POOL]['regions']['liaodong']['depth'] = 0
                with staging_supply.comparing_columns(game, state):
                    changed = assess(ids)
                    self.assertGreater(visits.call_count, n)
                self.assertEqual(changed, assess(ids))
                self.assertEqual(changed[1][0]['reserved'], 0)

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


RETURN_FIXTURE = ROOT / 'tests/fixtures/v3061-chibi-boundary-42.save.json.gz'
RETURN_FIXTURE_SHA = '37722174d832d9adfee97504f2b3ab5c2d50a2361a8747abd23799ebdcf3cc8e'
RETURN_CATALOG = ROOT / 'game/data/campaigns/208-10.json'
RETURN_SOURCE = 'nanyang'
RETURN_TARGET = 'yiyang'
RETURN_ACTOR = 146
RETURN_LANES = ('primary', 'fastest', 'minimum')


def historical_return_game(*, enabled=True, player=False):
    """Load the unchanged public observation fixture; derive player view on request."""
    if sha256(RETURN_FIXTURE.read_bytes()).hexdigest() != RETURN_FIXTURE_SHA:
        raise ValueError('Unexpected Chibi return fixture')
    game = Headless(Catalog(RETURN_CATALOG), record_journal=False)
    with gzip.open(RETURN_FIXTURE, 'rt', encoding='utf-8') as stream:
        game.load_save(json.load(stream), 0)
    state = game.state
    if enabled:
        budget.configure(state, 306)
    if player:
        state.player = state.cities[RETURN_SOURCE].owner
    return game


class ReturnPreview(TestCase):
    def loaded(self, **fixture_options):
        original = historical_return_game(player=True, **fixture_options)
        session = CampaignSession([RETURN_CATALOG])
        session.load_save(original.export_save(compact=True), 0)
        return session

    def query(self, session, **overrides):
        payload = dict(source=RETURN_SOURCE, target=RETURN_TARGET, officers=[RETURN_ACTOR],
                       route_mode='land', purpose='transfer', cargo=0, reserves=0, revision=session.revision)
        return session.preview_logistics(dict(payload, **overrides))

    def protected_forward(self, view, reference):
        # The archived baseline folds all three path identities, choices,
        # forward loads/refills, and the seasonal forward and return outlook.
        for lane in RETURN_LANES:
            view[lane]['logistics'].pop('return_grain')
        self.assertEqual(digest(view), reference)

    def test_historical_return_reference_through_session_and_exact_forward_quotes(self):
        game = historical_return_game()
        self.assertEqual(game.state.player, 'observer')
        units, divisor = 10_100, 5_000_000
        basic = ceil(Fraction(units * 750_000, divisor))
        reference = ceil(Fraction(units * 850_000, divisor))
        self.assertEqual((basic, reference), (1515, 1717))
        with grain_units.using(game.state):
            view = march_preview.preview_logistics(game, game.state, RETURN_SOURCE, RETURN_TARGET,
                [RETURN_ACTOR], 'land', 'transfer', 0, 0, game.revision)
        self.assertEqual(view['primary']['logistics']['return_grain'], reference)

        original = self.loaded(enabled=False)
        self.assertNotIn(budget.FIELD, original.game.state.extension)
        self.assertEqual(self.query(original)['primary']['logistics']['return_grain'], basic)

        session = self.loaded()
        before = (session.export_save(), session.revision, deepcopy(session.game.journal))
        for mode in ('land', 'fastest', 'minimum_grain'):
            with self.subTest(mode=mode), patch.object(session.game, '_travel_path',
                    wraps=session.game._travel_path) as paths, patch.object(budget, 'plan', wraps=budget.plan) as plans:
                view = self.query(session, route_mode=mode)
                reverse_paths = [call for call in paths.call_args_list if call.args[1:3] == (RETURN_TARGET, RETURN_SOURCE)]
                reverse_plans = [call for call in plans.call_args_list if call.args[2]['path'][0] == RETURN_TARGET]
                self.assertEqual(len(reverse_paths), 1)
                self.assertEqual(len(reverse_plans), 1)
                self.assertEqual(reverse_paths[0].args[3:5], ('liu_zhang', 'fastest'))
                for lane in RETURN_LANES:
                    self.assertEqual(view[lane]['logistics']['return_grain'], reference)
                    self.assertEqual(view[lane]['logistics']['weather']['outlook']['return_grain'], 1728)
                self.protected_forward(view, '85021b2a228fcf3a5e819fc42a50f4f8ec3ca9549b69b7ee2ca6adb01af770f4')
        with self.assertRaises(GameError):
            self.query(session, revision=session.revision-1)
        self.assertEqual((session.export_save(), session.revision, session.game.journal), before)

    def test_hostile_departure_has_no_stock_and_convoy_retains_capacity_quote(self):
        session = self.loaded()
        self.assertEqual(session.game.state.cities['xiangyang'].owner, 'wei')
        self.assertGreater(session.game.state.cities['xiangyang'].grain, 0)
        with patch.object(session.game, '_travel_path', wraps=session.game._travel_path) as paths, patch.object(
            staging_supply, 'available', wraps=staging_supply.available
        ) as supplies:
            view = self.query(session, target='xiangyang', purpose='attack')
        reverse = [call for call in paths.call_args_list if call.args[1:3] == ('xiangyang', RETURN_SOURCE)]
        self.assertEqual(len(reverse), 1)
        self.assertEqual(reverse[0].args[3:5], ('liu_zhang', 'fastest'))
        self.assertTrue(all(call.args[1].id != 'xiangyang' for call in supplies.call_args_list))
        for lane in RETURN_LANES:
            self.assertIsNone(view[lane]['logistics']['return_grain'])
            self.assertEqual(view[lane]['logistics']['weather']['outlook']['return_grain'], 1473)
        self.protected_forward(view, '723f940e40c71cf637c2a2ab543bc4595dbde2148cbb20aef883d33338a2ff3b')

        carrying = CampaignSession([RETURN_CATALOG])
        carrying.command('new', dict(faction='wu', seed=2026, weather_rules_version=23,
            weather_forecast_version=231, army_ration_budget_rules_version=306,
            transport_capacity_rules_version=303), carrying.revision)
        convoy = self.query(carrying, source='poyang', target='xindu', officers=[170],
                            purpose='convoy', cargo=5000, reserves=250)
        self.assertTrue(all('capacity' in convoy[lane] for lane in RETURN_LANES))
        self.assertEqual(digest(convoy), 'b0551da60ea28b2e81a1294958baaaf5cc20bafb19a6b1a0ba142d408211f9c3')

    def test_same_revision_uses_available_stock_and_leaves_execution_unchanged(self):
        session = self.loaded()
        direct = self.loaded()
        payload = dict(source=RETURN_SOURCE, target=RETURN_TARGET, officers=[RETURN_ACTOR], route_mode='land')
        city = session.game.state.cities[RETURN_TARGET]
        original_stock = city.grain
        revision = session.revision

        with patch.object(staging_supply, 'held', wraps=staging_supply.held) as held:
            city.grain = 1515
            self.assertEqual(self.query(session)['primary']['logistics']['return_grain'], 1515)
            self.assertIn(RETURN_TARGET, [call.args[1] for call in held.call_args_list])
        city.grain -= 1
        self.assertIsNone(self.query(session)['primary']['logistics']['return_grain'])
        city.grain = original_stock
        self.assertEqual(self.query(session)['primary']['logistics']['return_grain'], 1717)
        self.assertEqual(session.revision, revision)

        route = session.game._travel_path
        def without_reverse(state, source, target, *args, **kwargs):
            return None if (source, target) == (RETURN_TARGET, RETURN_SOURCE) else route(
                state, source, target, *args, **kwargs)
        with patch.object(session.game, '_travel_path', side_effect=without_reverse):
            self.assertIsNone(self.query(session)['primary']['logistics']['return_grain'])

        session.command('transfer', payload, revision)
        direct.command('transfer', payload, direct.revision)
        self.assertEqual(session.export_save(), direct.export_save())
        self.assertEqual(session.game.journal, direct.game.journal)
        march = session.game.state.extension['travel']['marches'][-1]
        self.assertEqual(march['supply']['loaded'], 1717)

    def test_return_reference_across_stock_and_troop_counts(self):
        from random import Random
        rng = Random(3061)
        game = historical_return_game(player=True)
        state = game.state
        city = state.cities[RETURN_TARGET]
        actor = state.officers[RETURN_ACTOR]
        back = game._travel_path(state, RETURN_TARGET, RETURN_SOURCE, city.owner, 'fastest')
        self.assertEqual(len(back['routes']), 1)
        with grain_units.using(state):
            for _ in range(80):
                actor.troops = rng.randrange(1, 10001)
                city.grain = rng.randrange(2500)
                # Fixed historical one-leg fixture has 750000 work units for
                # basic departure and 850000 including the preferred tail meal.
                units = actor.troops + 100
                basic = ceil(Fraction(units * 750000, 5000000))
                preferred = ceil(Fraction(units * 850000, 5000000))
                expected = min(preferred, city.grain) if city.grain >= basic else None
                actual = march_preview._return_grain(game, state, [RETURN_ACTOR], back, city.owner, 'transfer')
                self.assertEqual(actual, expected, (actor.troops, city.grain))

    def test_no_weather_uses_the_unchanged_return_fallback(self):
        game = Headless(Catalog(RETURN_CATALOG), record_journal=False)
        game.command('new', dict(faction='wu', seed=2026), 0)
        state = game.state
        ident = state.cities['poyang'].roster.officer_ids[0]
        with grain_units.using(state):
            args = (game, state, 'poyang', 'xindu', [ident], 'land', 'transfer', 0, 0, game.revision)
            old = march_preview.preview_logistics(*args)
            budget.configure(state, 306)
            self.assertEqual(march_preview.preview_logistics(*args), old)
        self.assertIsNotNone(old['primary']['logistics']['return_grain'])

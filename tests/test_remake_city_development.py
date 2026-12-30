"""Authentic integer formulas, pure reads and paid shared city development."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import json
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
sys.path.insert(0, str(ROOT/'tests'))
from remake import capital_openings, city_development as development, command_books, large_city_population
from remake import domestic, economy_rules, treasures
from test_remake_economy_v2 import reference_adjusted
from remake.errors import GameError
from remake.campaign import Campaign, Catalog
from remake.city_economy import income_at, tier_at
from remake.session import CampaignSession
from test_remake_facilities import fixture
from test_remake_civil_staff_campaign import staff_catalog


class SequenceRng:
    def __init__(self, values):
        self.values = list(values)
        self.draws = 0

    def next(self):
        value = self.values[self.draws]
        self.draws += 1
        return value

    def __eq__(self, other):
        return isinstance(other, SequenceRng) and self.__dict__ == other.__dict__


def setup():
    game, state = fixture()
    state.extension[economy_rules.FIELD] = economy_rules.CURRENT
    game.catalog.data['city_income'] = {key: dict(gold=120, grain=400, reserves=100) for key in state.cities}
    state.extension['city_development'] = development.empty(game, state)
    return game, state


class DevelopmentTests(unittest.TestCase):
    def refuse(self, game, state, payload, owner='one'):
        before = deepcopy(state)
        with self.assertRaises((GameError, ValueError, TypeError)):
            development.execute(game, state, payload, owner)
        self.assertEqual(before, state)

    def test_forecast_reuses_production_only_while_all_inputs_match(self):
        from remake import city_economy
        game, state = setup()
        row = state.extension['city_development']['cities']['capital']
        facility = state.extension['facilities']['cities']['capital']
        income = lambda: city_economy._normal_income(game, 'capital', state, (217,4), None)
        with patch.object(game, '_ai_routes', (game.catalog.data, {}), create=True):
            with patch.object(development, 'adjust_income', wraps=development.adjust_income) as adjust:
                initial = income()
                income()['grain'] = -1
                self.assertEqual(initial, city_economy._normal_income(game, 'capital', state, (217,5), None))
                self.assertEqual(adjust.call_count, 1)
                for field in ('population', 'land', 'industry', 'governance'):
                    row[field] += 1
                    income()
                facility['damage'] += 1
                final = income()
                self.assertEqual(adjust.call_count, 6)
        self.assertEqual(final, income())

    def test_missing_extension_views_quotes_and_income_are_pure(self):
        game, state = setup()
        del state.extension['city_development']
        before = deepcopy(state)
        view = development.view(game, state)
        self.assertEqual(view['cities']['capital']['population'], 150000)
        self.assertEqual(view['cities']['enemy']['population'], 100000)
        self.assertEqual(view['cities']['border']['population'], 50000)
        self.assertEqual(set(view['cities']['capital']['actor_quotes']), {'1', '2', '3', '4', '5', '7'})
        self.assertEqual(view['cities']['enemy']['actor_quotes'], {})
        self.assertEqual(development.quote(game, state, 'capital', 1, 'develop_land')['gold_min'], 18)
        development.validate(game, state)
        for city in state.cities:
            base = game.catalog.data['city_income'][city]
            town = state.extension['facilities']['cities'][city]['town']
            opening = view['cities'][city]
            expected = dict(base, grain=reference_adjusted(base['grain'], opening['population'], town,
                                                           opening['land'], opening['land'], 60, 60))
            self.assertEqual(development.adjust_income(game, state, city, base), expected)
        self.assertEqual(before, state)

    def test_intellect_gold_bands_and_exact_effect_floor_order(self):
        game, state = setup()
        for actor, expected in ((2, (10, 18)), (3, (14, 22)), (1, (18, 26))):
            offer = development.quote(game, state, 'capital', actor, 'develop_land')
            self.assertEqual((offer['gold_min'], offer['gold_max']), expected)
        # Intellect90, cost26, R17: floor(26*.9)=23; floor(23*1.7)=39.
        state.rng = SequenceRng([4, 7])
        details = development.execute(game, state, dict(city='capital', actor=1, kind='develop_land'), 'one')
        self.assertEqual(details, dict(actor='person-1', development='land', gold=26,
            before=450, after=454, gain=4, governance_before=70, governance_after=72, gain_scale=10))
        self.assertEqual(state.cities['capital'].gold, 974)
        self.assertEqual(state.rng.draws, 2)
        self.assertEqual(state.events[-1]['kind'], 'city_developed')
        self.assertEqual(command_books.remaining(state, 'one'), 2)
        development.validate(game, state)

    def test_governor_bonus_rates_appointment_and_all_development_quotes(self):
        game, state = setup()
        state.extension['treasury'] = treasures.empty(game, state)
        governor = state.officers[1]
        treasures.set_governor(game, state, dict(city='capital', officer=1), 'one')
        profile = governor.profile
        for intellect, bonus in ((59, 0), (60, 5), (74, 5), (75, 10), (89, 10),
                                 (90, 11), (91, 12), (98, 19), (99, 20)):
            with self.subTest(intellect=intellect):
                governor.profile = replace(profile, intellect=intellect)
                offer = development.quote(game, state, 'capital', 3, 'develop_land')
                self.assertEqual(offer['governor_bonus_percent'], bonus)
        governor.profile = profile

        state.officers[5].profile = replace(state.officers[5].profile, intellect=99)
        treasures.set_governor(game, state, dict(city='capital', officer=5), 'one')
        for kind, minimum, maximum in (('develop_land', 2, 5), ('develop_industry', 2, 5),
                                        ('develop_population', 900, 2200)):
            with self.subTest(kind=kind):
                state.rng = SequenceRng([4, 7])
                saved = deepcopy(state)
                offer = development.view(game, state)['cities']['capital']['actor_quotes']['1'][kind]
                self.assertEqual(state, saved)
                self.assertEqual(offer['intellect'], 90)
                self.assertEqual(offer['governor_bonus_percent'], 20)
                self.assertEqual((offer['gain_min'], offer['gain_max']), (minimum, maximum))
                result = development.execute(game, state, dict(city='capital', actor=1, kind=kind), 'one')
                self.assertEqual((result['gain'], result['gold'], state.rng.draws), (maximum, 26, 2))

        city = state.extension['city_development']['cities']['capital']
        city['population'] = development.LIMITS['population'] - 100
        capped = development.quote(game, state, 'capital', 1, 'develop_population')
        self.assertEqual((capped['gain_min'], capped['gain_max']), (100, 100))
        state.extension['travel']['marches'] = [dict(officers=[5])]
        self.assertEqual(development.quote(game, state, 'capital', 1, 'develop_land')['governor_bonus_percent'], 11)

    def test_quote_extrema_equal_exhaustive_effects_for_every_intellect_and_cap_boundary(self):
        game, state = setup()
        row = state.extension['city_development']['cities']['capital']
        rng = deepcopy(state.rng)
        # The production profile domain is1..100; include0/100 as calculation
        # boundaries without weakening the real officer-profile validator.
        with patch.object(development, '_profile') as profile:
            for intellect in range(101):
                profile.return_value = SimpleNamespace(intellect=intellect)
                costs = development._gold_choices(intellect)
                for kind, field in development.ACTIONS.items():
                    quantum = 100 if field == 'population' else 1
                    cap = development.LIMITS[field]
                    boundaries = (0, 1, 30, 31, 32, 50) if field == 'population' else range(6)
                    before_values = {0, cap//quantum//2*quantum,
                        *(max(0, cap-units*quantum) for units in boundaries)}
                    for before in before_values:
                        row[field] = before
                        # Independent oracle over every cost and effect roll.
                        outcomes = []
                        for cost in costs:
                            for roll in range(10, 18):
                                units = max(1, (cost*intellect//100)*roll//10)
                                if field == 'population':
                                    units = max(1, units//2)
                                else:
                                    units = min(5, (units + 9) // 10)
                                outcomes.append(min(units*quantum, cap-before))
                        for governance in (0, 49, 50, 70, 98, 99, 100):
                            row['governance'] = governance
                            offer = development.quote(game, state, 'capital', 1, kind)
                            threshold = 3100 if field == 'population' else 4
                            governance_gains = [min(100, governance+1+(gain >= threshold))-governance for gain in outcomes]
                            context = (intellect, kind, before, governance)
                            self.assertEqual((offer['gain_min'], offer['gain_max']),
                                             (min(outcomes), max(outcomes)), context)
                            self.assertEqual((offer['governance_gain_min'], offer['governance_gain_max']),
                                             (min(governance_gains), max(governance_gains)), context)
        self.assertEqual(state.rng, rng, 'Exhaustive quote checks must not draw campaign RNG')

    def test_same_city_same_actor_can_spend_more_than_one_order(self):
        game, state = setup()
        state.rng = SequenceRng([0, 0, 0, 0, 0, 0])
        for _ in range(3):
            development.execute(game, state, dict(city='capital', actor=1, kind='develop_industry'), 'one')
        self.assertEqual(command_books.remaining(state, 'one'), 0)
        self.assertEqual(state.rng.draws, 6)
        self.refuse(game, state, dict(city='capital', actor=1, kind='develop_industry'))

    def test_population_units_and_actual_cap_governance(self):
        game, state = setup()
        row = state.extension['city_development']['cities']['capital']
        state.rng = SequenceRng([4, 7, 4, 7, 4, 7])
        result = development.execute(game, state, dict(city='capital', actor=1, kind='develop_population'), 'one')
        self.assertEqual(result['gain'], 1900)  # floor(39/2) hundreds.
        self.assertEqual(result['governance_after'], 71)
        row.update(land=998, governance=98)
        result = development.execute(game, state, dict(city='capital', actor=1, kind='develop_land'), 'one')
        self.assertEqual((result['gain'], result['governance_after']), (1, 99))
        result = development.execute(game, state, dict(city='capital', actor=1, kind='develop_land'), 'one')
        self.assertEqual((result['gain'], result['governance_after']), (0, 100))
        self.refuse(game, state, dict(city='capital', actor=1, kind='develop_land'))

    def test_refusals_precede_initialization_draws_and_payment(self):
        game, state = setup()
        del state.extension['city_development']
        payload = dict(city='capital', actor=1, kind='develop_land')
        for malformed in ({}, {**payload, 'amount': 99}, {**payload, 'kind': 'patrol'},
                          {**payload, 'actor': True}, {**payload, 'actor': '1'},
                          {**payload, 'city': 'enemy'}, {**payload, 'actor': 6}):
            self.refuse(game, state, malformed)
        state.cities['capital'].gold = 25
        self.refuse(game, state, payload)
        state.cities['capital'].gold = 1000
        state.extension['travel']['marches'] = [dict(officers=[1])]
        self.refuse(game, state, payload)
        state.extension['travel']['marches'] = []
        state.battle = dict(attackers=[dict(id=1)], defenders=[])
        self.refuse(game, state, payload)
        state.battle = None
        state.officers[1].health = 0
        self.refuse(game, state, payload)

    def test_income_independent_production_fields_and_difficulty(self):
        game, state = setup()
        row = state.extension['city_development']['cities']['capital']
        base = dict(gold=120, grain=400, reserves=100)
        opening = dict(base, grain=reference_adjusted(400, 150_000, 3, 450, 450, 60, 60))
        for difficulty in ('easy', 'normal', 'hard'):
            state.extension['difficulty'] = difficulty
            self.assertEqual(development.adjust_income(game, state, 'capital', base), opening)
        state.extension['difficulty'] = 'normal'
        row['land'] += 60
        changed = development.adjust_income(game, state, 'capital', base)
        self.assertGreater(changed['grain'], opening['grain'])
        self.assertEqual(changed['gold'], base['gold'])
        self.assertEqual(changed['reserves'], base['reserves'])
        for difficulty in ('easy', 'normal', 'hard'):
            state.extension['difficulty'] = difficulty
            self.assertEqual(development.adjust_income(game, state, 'capital', base), changed)
        row['population'] *= 2
        self.assertEqual(development.adjust_income(game, state, 'capital', base)['reserves'], 200)
        row['population'] = 0
        self.assertEqual(development.adjust_income(game, state, 'capital', base), dict(gold=0, grain=0, reserves=0))
        for governance, tax in ((0, 50), (50, 50), (51, 60), (70, 60), (71, 70), (80, 70),
                                (81, 80), (90, 80), (91, 90), (99, 90), (100, 100)):
            self.assertEqual(development.tax_rate(governance), tax)
        self.assertEqual(base, dict(gold=120, grain=400, reserves=100))

    def test_grain_uses_continuous_population_and_town_caps_regardless_of_opening_population(self):
        game, state = setup()
        city = state.extension['city_development']['cities']['capital']
        facility = state.extension['facilities']['cities']['capital']
        for town, cap in ((1, 50_000), (2, 90_000), (3, 150_000)):
            facility['town'] = town
            for population in (0, 1_900, 2_000, 3_900, 4_000, cap - 100, cap, 200_000, cap - 2_100):
                with self.subTest(town=town, population=population):
                    city['population'] = population
                    expected = reference_adjusted(400, population, town, 450, 450, 60, 60)
                    for opening_population in (8_000, 157_000):
                        city['baseline']['population'] = opening_population
                        income = development.adjust_income(game, state, 'capital', {'grain': 400})
                        self.assertEqual(income['grain'], expected)

    def test_negative_events_exact_floor_order_and_separate_categories(self):
        for category, roll in (('population', 0), ('resources', 1), ('development', 2)):
            with self.subTest(category=category):
                game, state = setup()
                row = state.extension['city_development']['cities']['capital']
                row.update(governance=19, population=15900, land=159, industry=175)
                state.cities['capital'].gold = 159
                state.cities['capital'].grain = 175
                state.month += 1
                state.rng = SequenceRng([49, roll])
                result = development.month_rollover(game, state)
                self.assertEqual(len(result), 1)
                details = result[0]
                self.assertEqual(details['category'], category)
                self.assertEqual(state.rng.draws, 2)
                expected = dict(population_loss=3600, gold_loss=0, grain_loss=0, land_loss=0, industry_loss=0) if category == 'population' else dict(population_loss=0, gold_loss=72, grain_loss=80, land_loss=0, industry_loss=0) if category == 'resources' else dict(population_loss=0, gold_loss=0, grain_loss=0, land_loss=72, industry_loss=80)
                self.assertEqual({key: details[key] for key in expected}, expected)
                self.assertEqual(row['cooldown'], 6)
                before = deepcopy(state)
                self.assertEqual(development.month_rollover(game, state), [])
                self.assertEqual(before, state)
                for _ in range(6):
                    state.month += 1
                    self.assertEqual(development.month_rollover(game, state), [])
                self.assertEqual(row['cooldown'], 0)
                self.assertEqual(state.rng.draws, 2)

    def test_population_loss_at_cap_retains_valid_partial_hundred(self):
        game, state = setup()
        row = state.extension['city_development']['cities']['capital']
        row.update(population=1_999_999, governance=19)
        state.month += 1
        state.rng = SequenceRng([0, 0])
        result, = development.month_rollover(game, state)
        self.assertEqual((result['population_loss'], row['population']), (499_600, 1_500_399))
        development.validate(game, state)

    def test_chance_strict_boundary_and_neutral_or_stable_no_draw(self):
        for governance, threshold in ((49, 5), (39, 10), (29, 30), (19, 50)):
            game, state = setup()
            state.extension['city_development']['cities']['capital']['governance'] = governance
            state.rng = SequenceRng([threshold])
            state.month += 1
            self.assertEqual(development.month_rollover(game, state), [])
            self.assertEqual(state.rng.draws, 1)
        game, state = setup()
        state.extension['city_development']['cities']['neutral']['governance'] = 0
        state.month += 1
        state.rng = SequenceRng([])
        self.assertEqual(development.month_rollover(game, state), [])
        self.assertEqual(state.rng.draws, 0)

    def test_disasters_reuse_residual_and_do_not_draw_or_touch_governance(self):
        game, state = setup()
        row = state.extension['city_development']['cities']['capital']
        before_draws = state.rng.draws
        self.assertEqual(development.on_disaster(game, state, 'capital', 'drought', 10), dict(land_loss=45, industry_loss=0))
        self.assertEqual(development.on_disaster(game, state, 'capital', 'flood', 10), dict(land_loss=40, industry_loss=45))
        self.assertEqual((row['land'], row['industry'], row['governance']), (365, 405, 70))
        self.assertEqual(state.rng.draws, before_draws)

    def test_ai_uses_each_remaining_book_and_never_acts_for_player(self):
        game, state = setup()
        before = deepcopy(state)
        self.assertEqual(development.auto_turn(game, state, 'one'), [])
        self.assertEqual(before, state)
        state.phase = 'ai'
        orders = command_books.remaining(state, 'two')
        state.rng = SequenceRng([4, 7] * orders)
        direct = deepcopy(state)
        result = development.auto_turn(game, state, 'two')
        self.assertEqual(len(result), orders)
        self.assertEqual(command_books.remaining(state, 'two'), 0)
        for receipt in result:
            kind = next(kind for kind, field in development.ACTIONS.items() if field == receipt['development'])
            development.execute(game, direct, dict(city='enemy', actor=6, kind=kind), 'two')
            self.assertEqual(receipt['gold'], direct.events[-1]['details']['gold'])
        self.assertEqual(state.cities['enemy'].gold, direct.cities['enemy'].gold)
        self.assertEqual(state.extension['city_development']['cities'], direct.extension['city_development']['cities'])
        before = deepcopy(state)
        self.assertEqual(development.auto_turn(game, state, 'two'), [])
        self.assertEqual(before, state)

    def test_ai_repairs_its_weak_industry_before_other_development(self):
        game, state = setup()
        state.phase = 'ai'
        city = state.extension['city_development']['cities']['enemy']
        city['industry'] = 2
        state.rng = SequenceRng([0, 0] * command_books.remaining(state, 'two'))

        result = development.auto_turn(game, state, 'two')

        self.assertEqual(result[0]['development'], 'industry')
        self.assertGreater(city['industry'], 2)
        self.assertEqual(command_books.remaining(state, 'two'), 0)

    def test_ownership_preserves_metrics_and_validation_rejects_tampered_schema(self):
        game, state = setup()
        row = state.extension['city_development']['cities']['capital']
        row.update(land=900, population=987600, governance=31)
        state.cities['capital'].owner = 'two'
        development.synchronize(game, state)
        self.assertEqual((row['owner'], row['land'], row['population'], row['governance']), ('two', 900, 987600, 31))
        development.validate(game, state)
        for key, value in (('population', 2**53), ('population', 12345), ('land', True), ('cooldown', 7),
                           ('baseline', dict(row['baseline'], governance=99))):
            candidate = deepcopy(state)
            candidate.extension['city_development']['cities']['capital'][key] = value
            with self.assertRaises(ValueError):
                development.validate(game, candidate)
        game.catalog.data['city_development_rules'] = dict(enabled=False)
        self.refuse(game, state, dict(city='enemy', actor=6, kind='develop_land'), 'two')


class DevelopmentCampaignTests(unittest.TestCase):
    def test_development_passes_historical_population_cap_and_round_trips_save(self):
        catalog = Catalog(ROOT/'game/data/campaigns/217-07.json')
        game = Campaign(catalog)
        game.state = game._new('shu', 2026)
        ledger = game.state.extension['city_development']['cities']
        ledger['shujun']['population'] = 1_999_900
        offer = development.quote(game, game.state, 'shujun', 439, 'develop_population')
        self.assertEqual((offer['gain_min'], offer['gain_max']), (1000, 2600))
        game.command('develop_population', dict(city='shujun', actor=439), 0)
        saved = game.export_save()
        event = next(row for row in saved['state']['extension']['events']['items'] if row['kind'] == 'city_developed')
        after = game.state.extension['city_development']['cities']['shujun']['population']
        self.assertEqual((event['details']['before'], event['details']['after'], event['details']['gain']),
                         (1_999_900, after, after - 1_999_900))
        self.assertGreater(after, 2_000_000)
        restored = Campaign(catalog)
        restored.load_save(json.loads(json.dumps(saved)), 0)
        self.assertEqual(restored.export_save(), saved)

    def test_legacy_city_development_save_keeps_progress_and_income_baseline(self):
        path = ROOT/'game/data/campaigns/221-07.json'
        catalog = Catalog(path)
        legacy = Campaign(catalog)
        legacy.state = legacy._new('shu', 2026)
        pool = legacy.state.extension['city_development']
        pool['schema'] = 'tk2-city-development-v1'
        for key, row in pool['cities'].items():
            size = {'normal': 1, 'large': 2, 'giant': 3}[catalog.data['city_profiles'][key]['tier']]
            baseline = development.opening_view(catalog, key, schema=development.LEGACY_SCHEMA)
            row.update(baseline, baseline=baseline.copy())
        old_row = pool['cities']['shujun']
        old_row.update(land=482, population=151300, governance=72)
        save = legacy.export_save()
        restored = Campaign(catalog)
        with patch.object(restored, 'view', return_value={}):
            restored.load_save(json.loads(json.dumps(save)), 0)
        development.synchronize(restored, restored.state)
        self.assertEqual(restored.export_save(), save)
        self.assertEqual(restored.state.extension['city_development']['cities']['shujun'], old_row)
        self.assertNotEqual(development.opening_view(catalog, 'shujun'), old_row['baseline'])
        income = income_at(catalog.data, 'shujun', 221, 7)
        self.assertGreater(development.adjust_income(restored, restored.state, 'shujun', income)['grain'],
                           income['grain'])

    def test_luoyang_fixed_opening_preserves_previous_saves(self):
        directory = ROOT/'game/data/campaigns'
        early = ('184-02', '188-06', '190-01')
        for scenario in (*early, '191-10', '221-07', '263-05'):
            with self.subTest(scenario=scenario):
                catalog = Catalog(directory/f'{scenario}.json')
                faction = catalog.data['initial_owners']['henan']
                game = Campaign(catalog)
                game.state = game._new(faction, 2026)
                pool = game.state.extension['city_development']
                baseline = pool['cities']['henan']['baseline']
                self.assertEqual(pool['cities']['henan']['population'], baseline['population'])
                if scenario in early:
                    self.assertEqual(development.opening_view(catalog, 'henan')['population'], 203_100)
                    self.assertEqual(baseline['population'], 203_100)
                    repeated = game._new(faction, 7)
                    self.assertEqual(repeated.extension['city_development']['cities']['henan']['baseline'],
                                     baseline)
                    self.assertEqual(game.state.rng.draws, 0)
                save = game.export_save()
                restored = Campaign(catalog)
                with patch.object(restored, 'view', return_value={}):
                    restored.load_save(json.loads(json.dumps(save)), 0)
                self.assertEqual(restored.export_save(), save)

                for schema in (development.PREVIOUS_SCHEMA, development.SEEDED_SCHEMA):
                    with self.subTest(schema=schema):
                        old = development.empty(game, game.state, schema=schema)
                        old_luoyang = old['cities']['henan']
                        self.assertNotEqual(old_luoyang['baseline']['population'], baseline['population'])
                        old_luoyang['population'] += 500
                        game.state.extension['city_development'] = old
                        save = game.export_save()
                        with patch.object(restored, 'view', return_value={}):
                            restored.load_save(json.loads(json.dumps(save)), restored.revision)
                        development.synchronize(restored, restored.state)
                        self.assertEqual(restored.export_save(), save)

    def test_historical_openings_preserve_previous_population_baselines(self):
        catalog = Catalog(ROOT/'game/data/campaigns/249-01.json')
        game = Campaign(catalog)
        game.state = game._new(catalog.data['initial_owners']['danyang'], 2026)
        large_city_baselines = development.empty(game, game.state, schema=development.LARGE_CITY_SCHEMA)['cities']
        old_catalog = Catalog(ROOT/'game/data/campaigns/249-01.json')
        older_game = Campaign(old_catalog)
        with patch.object(capital_openings, 'opening', return_value={}):
            older_game.state = older_game._new(catalog.data['initial_owners']['danyang'], 2026)
        self.assertNotEqual(older_game.state.cities['henan'].gold, game.state.cities['henan'].gold)
        self.assertNotEqual(older_game.state.extension['facilities'], game.state.extension['facilities'])
        large = set(large_city_population.OPENINGS)
        for schema, capitals_and_giants in (
                (development.LUOYANG_SCHEMA, {'henan', 'jingzhao', 'wei', 'yingchuan', 'shujun', 'danyang'}),
                (development.GIANT_CITY_SCHEMA, {'henan', 'jingzhao'}),
                (development.CAPITAL_SCHEMA, set()),
                (development.LARGE_CITY_SCHEMA, set())):
            with self.subTest(schema=schema):
                if schema in (development.CAPITAL_SCHEMA, development.LARGE_CITY_SCHEMA):
                    older_game.state = deepcopy(game.state)
                old = development.empty(older_game, older_game.state, schema=schema)
                for key, row in old['cities'].items():
                    differs = {field for field in development.LIMITS
                               if row['baseline'][field] != large_city_baselines[key]['baseline'][field]}
                    if key in large and schema != development.LARGE_CITY_SCHEMA:
                        self.assertEqual(differs, {'population'}, key)
                    else:
                        self.assertEqual(bool(differs), key in capitals_and_giants, key)
                    if differs or row['population'] % 1000 == 0:
                        row['population'] += 500
                older_game.state.extension['city_development'] = old
                save = older_game.export_save()
                restored = Campaign(catalog)
                with patch.object(restored, 'view', return_value={}):
                    restored.load_save(json.loads(json.dumps(save)), 0)
                development.synchronize(restored, restored.state)
                self.assertEqual(restored.export_save(), save)

    def test_dated_opening_estimates_preserve_v8_through_v10_saves(self):
        catalog = Catalog(ROOT/'game/data/campaigns/200-01.json')
        game = Campaign(catalog)
        game.state = game._new(catalog.data['initial_owners']['qiao'], 2026)
        for schema, city in ((development.HUNDRED_PLACE_SCHEMA, 'hefei'),
                             (development.ORDINARY_CITY_SCHEMA, 'xijun'),
                             (development.COMMANDERY_SCHEMA, 'guonei')):
            with self.subTest(schema=schema):
                old = development.empty(game, game.state, schema=schema)
                old['cities'][city]['population'] += 500
                self.assertNotEqual(old['cities'][city]['baseline'], development.opening_view(catalog, city))
                game.state.extension['city_development'] = old
                save = game.export_save()
                restored = Campaign(catalog)
                with patch.object(restored, 'view', return_value={}):
                    restored.load_save(json.loads(json.dumps(save)), 0)
                development.synchronize(restored, restored.state)
                self.assertEqual(restored.export_save(), save)

    def test_real_ai_turn_executes_the_same_paid_development_and_seeded_effect(self):
        data = deepcopy(staff_catalog(free=False).data)
        data['city_development_rules'].update(enabled=True, ai_enabled=True)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'actual-development-ai.json'
            path.write_text(json.dumps(data, ensure_ascii=False))
            game = Campaign(Catalog(path))
        with patch.object(game, 'view', return_value={}):
            game.command('new', dict(faction='wu', seed=2026), 0)
        # Leave actual staff hiring active, but reserve competing troop/reward
        # orders so a productive development opportunity genuinely exists.
        domestic.appointments(game.state, 'shu')['policy']['reserve_target'] = 0
        game.state.extension['treasury']['factions']['shu']['enabled'] = False
        # Exercise the full strategic AI turn. Only aggregate response rendering
        # is omitted; appointments, budget competition and commands are real.
        real_execute = development.execute
        calls = []

        def compare_service(current_game, state, payload, owner, **context):
            expected = deepcopy(state)
            before_gold = state.cities[payload['city']].gold
            before_books = command_books.remaining(state, owner)
            before_draws = state.rng.draws
            actual = real_execute(current_game, state, payload, owner, **context)
            expected_receipt = real_execute(current_game, expected, payload, owner)
            self.assertEqual(actual, expected_receipt)
            self.assertEqual(state, expected)
            self.assertEqual(state.cities[payload['city']].gold, before_gold-actual['gold'])
            self.assertEqual(command_books.remaining(state, owner), before_books-1)
            self.assertEqual(state.rng.draws, before_draws+2)
            self.assertNotEqual(owner, state.player)
            calls.append((owner, deepcopy(payload)))
            return actual

        with patch.object(development, 'execute', side_effect=compare_service), \
                patch.object(game, 'view', return_value={}):
            turn = game.state.turn
            game.command('end_turn', {}, game.revision)
            self.assertEqual(game.state.phase, 'ai')
            while game.state.phase == 'ai':
                game.command('ai', dict(turn=turn), game.revision)
        self.assertTrue(calls, 'A real faction AI must actually commit development, not just quote it')
        self.assertGreater(len(calls), len({owner for owner, _ in calls}),
                           'A faction with remaining orders can develop more than once')
        game.validate(game.state)

    def test_all_29_opening_income_previews_and_three_saved_developments(self):
        paths = [path for path in sorted((ROOT/'game/data/campaigns').glob('*.json')) if path.name != 'index.json']
        self.assertEqual(len(paths), 29)
        session = CampaignSession(paths)
        examples, reviewed_baselines = {}, {}
        ordinary_cities = set()
        commanderies = json.loads((ROOT/'game/config/campaigns/commandery-history.json').read_text())
        new_commanderies = set(commanderies['new_sites'])
        dated_additions = new_commanderies | {'guonei', 'guangwei'}
        guangwei_series_start = development._ORDINARY_CITY_OPENINGS['guangwei'][0][0]
        for path in paths:
            with self.subTest(scenario=path.stem):
                catalog = session.catalogs['mainland' + path.stem]
                game = Campaign(catalog)
                # Full aggregate response serialization is exercised once per
                # opening below. Skip only repeated unrelated UI quote builds;
                # real copy transactions, event validation and saves still run.
                with patch.object(game, 'view', return_value={}):
                    game.command('new', dict(faction=next(iter(catalog.factions)), seed=2026), 0)
                before = game.export_save()
                view = game.view()['catalog']['city_development']
                self.assertEqual(set(view['cities']), set(game.state.cities))
                for field in development.LIMITS:
                    self.assertGreater(len({row[field] for row in view['cities'].values()}), 10)
                named = ('henan', 'jingzhao', 'wei', 'yingchuan', 'shujun', 'danyang', 'wenshan',
                         'hefei', 'jiangxia', 'xincheng', 'wuyuan', 'shuofang', 'yunzhong')
                additional_openings = sorted(dated_additions & game.state.cities.keys())
                for key in dict.fromkeys((*named, *large_city_population.OPENINGS, *additional_openings)):
                    preview = session.preview_city(catalog.data['id'], key)['city']
                    baseline = view['cities'][key]['baseline']
                    self.assertEqual(preview['city_development'], baseline)
                    self.assertEqual(preview['income'], view['cities'][key]['income'])
                    examples[path.stem, key] = baseline
                    if key in ('henan', 'jingzhao'):
                        city = game.state.cities[key]
                        for field in ('gold', 'grain'):
                            self.assertEqual(preview[field], getattr(city, field))
                        for field in ('town', 'preparedness', 'damage'):
                            self.assertEqual(preview['facilities'][field], game.state.extension['facilities']['cities'][key][field])
                        active = sum(game.state.officers[ident].troops for ident in city.roster.officer_ids)
                        self.assertEqual(sum(officer['troops'] for officer in preview['officers']), active)
                        base = income_at(catalog.data, key, game.state.year, game.state.month)
                        damage = preview['facilities']['damage']
                        base['grain'] = reference_adjusted(base['grain'], baseline['population'],
                            preview['facilities']['town'], baseline['land'], baseline['land'], 60, 60)
                        expected_income = {field: amount * (100-damage) // 100 for field, amount in base.items()}
                        expected_income['grain'] *= 2
                        self.assertEqual(preview['income'], expected_income)
                for key, row in view['cities'].items():
                    expected = development.opening_view(catalog, key, seed=game.state.seed)
                    self.assertEqual({field: row[field] for field in development.LIMITS}, expected)
                    previous = development.opening_view(catalog, key, schema=development.CAPITAL_SCHEMA)
                    reviewed = development.opening_view(catalog, key, schema=development.LARGE_CITY_SCHEMA)
                    previous_population_format = development.opening_view(catalog, key, schema=development.HUNDRED_PLACE_SCHEMA)
                    # The reviewed Wu series covers both sides of the 234 split.
                    # Recombine for comparisons across old population schemas and
                    # check the allocation in each schema independently.
                    if key == 'wujun' and 'piling' in game.state.cities:
                        def whole(schema, district):
                            child = development.opening_view(catalog, 'piling', schema=schema)
                            total = district['population'] + child['population']
                            self.assertEqual(child['population'], total // 400 * 100)
                            return dict(district, population=total)
                        previous = whole(development.CAPITAL_SCHEMA, previous)
                        reviewed = whole(development.LARGE_CITY_SCHEMA, reviewed)
                        previous_population_format = whole(development.HUNDRED_PLACE_SCHEMA, previous_population_format)
                    reviewed_baselines[path.stem, key] = reviewed
                    changed = {field for field in development.LIMITS if reviewed[field] != previous[field]}
                    if key not in large_city_population.OPENINGS and key != 'piling' or (key == 'qiao' and path.stem < '221-01'):
                        self.assertFalse(changed, key)
                    else:
                        self.assertTrue(changed <= {'population'}, key)
                    population = reviewed['population']
                    delta = previous_population_format['population'] - population
                    if key == 'piling':
                        # The child uses the parent's exact hundred-place split.
                        self.assertIn(delta, (0, 100, 200, 300))
                    else:
                        self.assertIn(delta, range(100, 1000, 100) if population % 1000 == 0 else (0,))
                    self.assertEqual({field: expected[field] for field in development.LIMITS if field != 'population'},
                                     {field: reviewed[field] for field in development.LIMITS if field != 'population'})
                    date = (game.state.year, game.state.month)
                    # Yongyang predates the dated Guangwei population series at this site.
                    pre_guangwei = key == 'guangwei' and date < guangwei_series_start
                    early_changan = key == 'jingzhao' and date <= (190, 1)
                    if key in ('piling', 'wujun') and 'piling' in game.state.cities:
                        self.assertEqual(whole(development.SCHEMA, expected) if key=='wujun' else expected,
                                         previous_population_format)
                    elif key in new_commanderies:
                        old = development.opening_view(catalog, key, schema=development.ORDINARY_CITY_SCHEMA)
                        self.assertNotEqual(expected['population'], old['population'])
                        self.assertNotEqual(expected['population'] % 1000, 0)
                    elif key == 'guonei' or pre_guangwei or early_changan:
                        old = development.opening_view(catalog, key, schema=development.COMMANDERY_SCHEMA)
                        self.assertEqual(expected['population'] == old['population'],
                                         key == 'jingzhao' and date == (190, 1), (path.stem, key))
                    elif tier_at(catalog.data, key, *date) == 'normal' and key not in ('wuchang', 'luzon'):
                        ordinary_cities.add(key)
                        self.assertIn(key, development._ORDINARY_CITY_OPENINGS)
                        anchors = development._ORDINARY_CITY_OPENINGS[key]
                        self.assertTrue(anchors[0][0] <= date <= anchors[-1][0], (path.stem, key))
                        self.assertNotEqual(expected['population'] % 1000, 0, (path.stem, key))
                    else:
                        self.assertEqual(expected, previous_population_format, (path.stem, key))
                    base = income_at(catalog.data, key, game.state.year, game.state.month)
                    facility = game.state.extension['facilities']['cities'][key]
                    damage = facility['damage']
                    grain = reference_adjusted(base['grain'], expected['population'], facility['town'],
                                               expected['land'], expected['land'], 60, 60)
                    adjusted = dict(base, grain=grain)
                    expected_income = {field: amount * (100-damage) // 100 for field, amount in adjusted.items()}
                    expected_income['grain'] *= 2
                    self.assertEqual(row['income'], expected_income)
                    self.assertEqual(development.adjust_income(game, game.state, key, base), adjusted)
                    self.assertEqual(row['baseline'], expected)
                self.assertEqual(game.export_save(), before)
                restored = Campaign(catalog)
                with patch.object(restored, 'view', return_value={}):
                    restored.load_save(json.loads(json.dumps(before)), 0)
                self.assertEqual(restored.export_save(), before)
                game = restored
                # Use the scenario's genuine resident actor and stock/command
                # budget; no roster/resource mutation or skipped chronology.
                choice = next((key, actor) for key, row in view['cities'].items()
                              for actor in row['eligible_actors']
                              if all(row['actor_quotes'][str(actor)][kind]['eligible'] for kind in development.ACTIONS))
                key, actor = choice
                for kind, field in development.ACTIONS.items():
                    previous = deepcopy(game.state.extension['city_development']['cities'][key])
                    with patch.object(game, 'view', return_value={}):
                        game.command(kind, dict(city=key, actor=actor), game.revision)
                    game.validate(game.state)
                    current = game.state.extension['city_development']['cities'][key]
                    self.assertGreater(current[field], previous[field])
                    self.assertGreaterEqual(current['governance'], previous['governance'])
                    restored = Campaign(catalog)
                    with patch.object(restored, 'view', return_value={}):
                        restored.load_save(json.loads(json.dumps(game.export_save())), 0)
                    self.assertEqual(restored.export_save(), game.export_save())
                    # The next development really runs on the restored state.
                    game = restored
                self.assertEqual(game.state.rng.draws, before['state']['rng']['draws']+6)
        self.assertEqual(ordinary_cities, set(development._ORDINARY_CITY_OPENINGS))
        self.assertEqual(examples['200-01', 'hefei']['population'], 1_300)
        self.assertEqual(examples['202-06', 'hefei']['population'], 8_700)
        self.assertEqual(examples['200-01', 'qiao']['population'], 23_700)
        self.assertGreater(examples['219-07', 'jiangxia']['population'], examples['208-10', 'jiangxia']['population'])
        for field in development.LIMITS:
            self.assertLess(examples['191-10', 'henan'][field], examples['184-02', 'henan'][field])
            self.assertLess(examples['191-10', 'henan'][field], examples['221-07', 'henan'][field])
        recovery = [examples[path.stem, 'henan']['population'] for path in paths
                    if path.stem >= '191-10']
        self.assertEqual(recovery, sorted(set(recovery)))
        self.assertEqual((recovery[0], recovery[-1]), (6_900, 198_200))
        self.assertEqual(examples['191-10', 'jingzhao']['population'], 207_500)
        self.assertEqual(reviewed_baselines['196-06', 'jingzhao']['population'], 86_000)
        for key, expected in {
            'wei': {'202-06': 107_000, '207-09': 75_000, '219-07': 137_000, '263-05': 127_000},
            'yingchuan': {'196-06': 59_000, '200-01': 93_000, '219-07': 142_000, '263-05': 111_000},
            'shujun': {'194-06': 152_000, '227-02': 193_000, '263-05': 205_000},
            'danyang': {'184-02': 24_000, '212-06': 50_000, '249-01': 146_000, '263-05': 175_000},
            'bajun': {'184-02': 49_000, '227-02': 68_500, '263-05': 88_000},
            'hanzhong': {'215-08': 93_300, '219-07': 33_000, '263-05': 72_000},
            'jiujiang': {'200-01': 56_000, '249-01': 111_000, '263-05': 73_000},
            'kuaiji': {'196-06': 61_000, '197-07': 58_000, '263-05': 101_000},
            'nanjun': {'207-09': 89_000, '221-07': 83_000, '227-02': 74_000, '263-05': 104_000},
            'nanyang': {'184-02': 68_000, '198-03': 49_000, '263-05': 93_000},
            'qiao': {'200-01': 55_300, '221-07': 71_400, '263-05': 87_000},
            'wuchang': {'184-02': 29_000, '227-02': 91_000, '234-02': 79_000, '263-05': 97_000},
            'wujun': {'184-02': 64_000, '200-01': 76_000, '263-05': 109_000},
            'xiangyang': {'207-09': 112_000, '208-10': 97_000, '263-05': 111_000},
        }.items():
            for scenario, population in expected.items():
                self.assertEqual(reviewed_baselines[scenario, key]['population'], population, (scenario, key))
        for field in ('land', 'industry', 'population'):
            self.assertGreater(examples['184-02', 'shujun'][field], examples['184-02', 'wenshan'][field])


class AgriculturalRegionTests(unittest.TestCase):
    path = ROOT/'game/data/campaigns/208-10.json'

    def test_geographic_factor_hits_only_production_and_roundtrips(self):
        from remake import agriculture
        from remake.city_economy import monthly_income
        session = CampaignSession([self.path], record_journal=False)
        payload = dict(faction='wei', seed=2026, full_world=True)
        base = session.command('new',payload,0)
        old = session.game.state
        baseline = {key:monthly_income(session.game, key, old) for key in old.cities}
        view = session.command('new',dict(payload,agriculture=1),session.revision)
        state = session.game.state
        self.assertEqual(old.rng, state.rng)
        self.assertEqual(old.cities, state.cities)
        self.assertGreater(agriculture.natural(session.game.catalog, 'wujun'),
                           agriculture.natural(session.game.catalog, 'dunhuang'))
        for key, expected in baseline.items():
            self.assertIn(key, agriculture.BASE)
            factor = view['catalog']['city_agriculture'][key]['farming']['natural']
            self.assertTrue(850 <= factor <= 1150)
            self.assertEqual(monthly_income(session.game, key, state),
                             dict(expected,grain=(expected['grain']*factor+500)//1000))
            self.assertNotIn('farming',base['catalog']['city_agriculture'][key])
        saved = session.export_save(compact=True)
        session.load_save(saved, session.revision)
        self.assertEqual(saved,session.export_save(compact=True))
        for bad in (-1, 99, True, '1'):
            with self.assertRaises(GameError):
                session.command('new',dict(payload,agriculture=bad),session.revision)
            self.assertEqual(saved,session.export_save(compact=True))

    def test_paid_fields_revalidate_and_preserve_tenure(self):
        from remake import agriculture as ag
        session = CampaignSession([self.path], record_journal=False)
        view = session.command('new', dict(faction='wei', seed=2026, agriculture=3), 0)
        key = 'henan'
        city = view['catalog']['city_development']['cities'][key]
        ident = city['eligible_actors'][0]
        order = dict(city=key, actor=ident, farm='civil')
        original = session.export_save(compact=True)
        for kind, project in [('develop_industry','civil'), ('develop_land','bad'), ('develop_land',None)]:
            with self.assertRaises(GameError):
                session.command(kind, dict(order, farm=project), session.revision)
            self.assertEqual(original, session.export_save(compact=True))
        last_rate = 0
        for level in (1, 2, 3):
            prior = session.game.state
            gold = prior.cities[key].gold
            draws = prior.rng.draws
            view = session.command('develop_land', order, session.revision)
            state = session.game.state
            self.assertEqual(state.rng.draws, draws + 2)
            self.assertLess(state.cities[key].gold, gold)
            info = view['catalog']['city_agriculture'][key]['farming']
            self.assertEqual(view['catalog']['city_agriculture']['yingchuan']['farming']['policy'], '許下屯田')
            self.assertEqual(info['level'], level)
            self.assertEqual(info['office'], ('典農都尉','典農校尉','典農中郎將')[level-1])
            split = info['split']
            self.assertEqual(split['harvest']*6//10, split['public'])
            self.assertEqual(split['harvest'], split['public']+split['retained'])
            self.assertEqual(view['catalog']['city_income'][key]['grain'], split['ordinary']+split['public'])
            self.assertGreater(info['total'], info['natural'])
            self.assertGreaterEqual(info['total'], last_rate)
            last_rate = info['total']
            self.assertLessEqual(info['total'], info['natural'] * 108//100)
            self.assertEqual(ag.factor(session.game, state, key), info['total'])
        saved = session.export_save(compact=True)
        session.load_save(saved, session.revision)
        self.assertEqual(saved, session.export_save(compact=True))
        game, state = session.game, session.game.state
        ag.appoint(state, state.cities[key], 'water', ident)
        self.assertEqual(ag.details(game, state, key)['level'], 1)
        ag.appoint(state, state.cities['hanzhong'], 'civil', None)
        with patch.object(game, '_march_ids', return_value={ident}) as absent:
            ag.vacate_departures(game, state)
            absent.assert_called_once_with(state)
        self.assertIsNone(ag.details(game, state, key)['officer'])
        state.cities[key].owner = 'wu'
        development.synchronize(game, state)
        self.assertEqual(ag.factor(game, state, key), ag.natural(game.catalog, key))
        self.assertNotIn(key, state.extension[ag.FIELD]['projects'])

    def test_regional_husbandry_and_animal_traction_are_distinct(self):
        from remake import agriculture as ag
        session = CampaignSession([self.path], record_journal=False)
        view = session.command('new', dict(faction='realm_yamatai', full_world=True,
                                          seed=2026, agriculture=ag.OXEN), 0)
        game, state = session.game, session.game.state
        key = 'yamatai'
        actor = view['catalog']['city_development']['cities'][key]['eligible_actors'][0]
        original = session.export_save(compact=True)
        for kind in ag.CIVIL:
            with self.assertRaisesRegex(GameError, '屯田'):
                session.command('develop_land', dict(city=key,actor=actor,farm=kind),session.revision)
            self.assertEqual(original,session.export_save(compact=True))
        with ag.reading_duty(game,state):
            for district in 'tsushima iki matsura ito na fumi yamatai kuna toma mokji baekje'.split():
                city = state.cities[district]
                self.assertEqual(ag.oxen(game,state,city)['total'],0)
                self.assertEqual(ag.private_teams(state,city,1),0)
                self.assertFalse(set(ag.options(game,state,city)) & ag.CIVIL.keys())
                self.assertIn('water',ag.options(game,state,city))
            for district in 'zhouhu buyeo danhan east_xianbei kangju dayuan khwarazm taxila paithan'.split():
                city = state.cities[district]
                self.assertEqual(ag.oxen(game,state,city)['local'],18)
            for district in 'dongye yilou saro gaya shule shanshan'.split():
                self.assertEqual(ag.oxen(game,state,state.cities[district])['local'],8)
            self.assertEqual(ag.oxen(game,state,state.cities['okjeo'])['local'],4)
            self.assertFalse(ag.oxen(game,state,state.cities['zhouhu'])['incoming'])
        session.command('develop_land',dict(city=key,actor=actor),session.revision)
        saved = session.export_save(compact=True)
        self.assertNotEqual(saved,original)
        session.load_save(saved,session.revision)
        self.assertEqual(session.export_save(compact=True),saved)
        state = game.state
        site = state.cities[key]
        site.owner = 'wei'
        self.assertEqual(ag.oxen(game,state,site)['total'],0)
        state.extension[ag.FIELD]['mode'] = ag.AUTO
        self.assertIn('civil',ag.options(game,state,site))

    def test_draft_oxen_capacity_and_delivery_invalidation(self):
        from remake import agriculture as ag, city_economy
        game = Campaign(Catalog(self.path), record_journal=False)
        state = game._new('wei', 2026)
        ag.configure(game, state, ag.OXEN)
        source, target, third = (state.cities[k] for k in ('hedong','henan','yingchuan'))
        for city in (source,target,third):
            city.owner = 'wei'
        row = state.extension['city_development']['cities'][target.id]
        row['population'] = 50000
        def leg(a,b):
            return dict(id=a.id+'-'+b.id, mode='land', **{'from':a.id,'to':b.id})
        road = leg(source,target)
        branch = leg(source,third)
        # Use duplicate routes so a source can never be allocated twice to one recipient.
        with patch.dict(game.catalog.data, travel_routes=[road,dict(road),branch]), \
             patch.object(ag, '_district_shares', wraps=ag._district_shares) as allocate, \
             patch.object(game, '_ai_routes', (game.catalog.data, {}), create=True):
            game.catalog.__dict__.pop('farm_border_routes', None)
            with ag.reading_duty(game, state):
                self.assertEqual(ag.oxen(game, state, source)['local'], 18)
                for c in (target,third,target):
                    supply = ag.oxen(game, state, c)
                    self.assertEqual(supply['incoming'], {'hedong':5})
                    self.assertEqual(supply['total'], 13)
                allocate.assert_called_once()
            self.assertEqual(ag.recommend(game,state,target,False), 'civil')
            ag.appoint(state,target,'civil',None)
            self.assertEqual(ag.details(game,state,target.id)['teams'],10)
            high = city_economy.monthly_income(game,target.id,state)['grain']
            source.owner = 'shu'
            low = city_economy.monthly_income(game,target.id,state)['grain']
            self.assertLess(low,high)
            self.assertEqual(ag.details(game,state,target.id)['teams'],8)
            self.assertEqual(ag.recommend(game,state,target,False), 'civil_private')
            ag.appoint(state,target,'civil_private',None)
            self.assertEqual(ag.details(game,state,target.id)['teams'],20)
            private = ag.factor(game,state,target.id)
            source.owner = 'wei'
            self.assertEqual(ag.factor(game,state,target.id),private)
            branch['availability'] = {'from':[222,2]}
            self.assertEqual(ag.oxen(game,state,target)['total'],18)
            self.assertEqual(ag.oxen(game,state,third)['total'],8)
            state.year,state.month = 222,2
            self.assertEqual(ag.oxen(game,state,target)['total'],13)
            source.owner = 'neutral'
            self.assertEqual(ag.oxen(game,state,target)['total'],8)
            ag.appoint(state,target,'military',None)
            duty = ag.factor(game,state,target.id)
            source.owner = 'wei'
            self.assertEqual(ag.factor(game,state,target.id),duty)
            state.extension[ag.FIELD]['mode'] = ag.AUTO
            self.assertNotIn('oxen',ag.details(game,state,target.id))

    def cattle_opening(self):
        rules = json.loads((ROOT/'docs/verification/map-567/rules.json').read_text())
        session = CampaignSession([self.path], record_journal=False)
        view = session.command('new', dict(rules, seed=2026, faction='shu', full_world=True, agriculture=5), 0)
        offers = view['catalog']['city_agriculture']['jiangxia']['farming']['oxen']['offers']
        self.assertEqual([(q['source'], q['unit']) for q in offers], [('lujiang', 15), ('changsha', 18)])
        return session

    def test_cattle_two_sales_per_turn_persist_and_only_export_quota_resets(self):
        from remake import agriculture as ag, cattle_market as market, diplomacy
        session = self.cattle_opening()
        order = dict(city='jiangxia', action='buy_oxen', source='changsha', seller='han_xuan', amount=1, unit=18)

        def balances():
            state = session.game.state
            return (state.cities['jiangxia'].gold, state.cities['changsha'].gold,
                    command_books.remaining(state, 'shu'), market.remaining(state, 'changsha'),
                    diplomacy.relation(state, 'shu', 'han_xuan'), state.rng.draws)

        cash, paid, books, quota, score, rng = balances()
        for n in (1, 2):
            for bad in (dict(amount=True), dict(amount=0), dict(amount=3), dict(unit=12), dict(seller='wu')):
                old = balances()
                with self.assertRaises(GameError):
                    session.command('strategy', dict(order, **bad), session.revision)
                self.assertEqual(balances(), old)
            v = session.command('strategy', order, session.revision)
            ox = v['catalog']['city_agriculture']['jiangxia']['farming']['oxen']
            self.assertEqual((ox['purchased'], ox['public'], ox.get('shortage', 0)), (n, 8+n, 2-n))
            saved = session.export_save(compact=True)
            session.load_save(saved, session.revision)
            self.assertEqual(session.export_save(compact=True), saved)
            self.assertEqual(balances(), (cash-18*n, paid+18*n, books-n, quota-n, score+1, rng))
        with self.assertRaises(GameError):
            session.command('strategy', order, session.revision)
        game, state = session.game, session.game.state
        ledger = state.extension[ag.FIELD]['market']
        with patch.dict(ledger['sold'], changsha=5), self.assertRaises(ValueError):
            ag.validate(game, state)
        state.year += 1
        for _ in range(2):
            ag.promote(game, state)
        self.assertEqual(ledger, dict(year=state.year, bought={'jiangxia': 2}, sold={}))
        self.assertEqual(market.remaining(state, 'changsha'), 4)

    def test_cattle_live_terms_paths_and_batch_reads(self):
        from remake import agriculture as ag, cattle_market as market, diplomacy, route_network, strategy
        game = self.cattle_opening().game
        state = game.state
        buyer = state.cities['jiangxia']
        pair = diplomacy._pair('shu', 'han_xuan')
        pool = diplomacy._pool(state)
        def prices():
            return {bid['source']:bid['unit'] for bid in market.offers(game, state, buyer)}
        with patch.object(market, '_network', wraps=market._network) as scan, ag.reading_duty(game, state):
            self.assertEqual(prices()['changsha'], 18)
            with patch.dict(pool['relations'], {pair:0}):
                self.assertNotIn('changsha', prices())
            with patch.dict(pool.setdefault('commerce', {}), {pair:state.turn+4}):
                self.assertEqual(prices()['changsha'], 12)
            with patch.object(buyer, 'gold', 17), self.assertRaises(GameError):
                market.execute(game, state, buyer, dict(city=buyer.id, action='buy_oxen', source='changsha',
                                                        seller='han_xuan', amount=1, unit=18))
            self.assertNotIn('market', state.extension[ag.FIELD])
            scan.assert_called_once()
        with patch.object(diplomacy, 'active_conflicts', return_value=(set(), {('han_xuan','shu')})):
            self.assertNotIn('changsha', prices())
        with patch.object(game, '_known_routes', return_value=[]):
            self.assertFalse(prices())
        def leg(a, b, mode):
            return {'from':a, 'to':b, 'mode':mode, 'one_way':True, 'id':a+b}
        road = leg('changsha', buyer.id, 'sea')
        with patch.object(game, '_known_routes', return_value=[road]):
            self.assertEqual(prices(), {'changsha':18})
            with patch.object(route_network, 'denied', return_value={road['id']}):
                self.assertFalse(prices())
            with patch.object(strategy, 'blocked_ports', return_value=[('changsha',road['id'])]):
                self.assertFalse(prices())
        with patch.object(game, '_known_routes', return_value=[leg(buyer.id, 'changsha', 'river')]):
            self.assertFalse(prices())
        via = state.cities['henan']
        chain = [leg('changsha', via.id, 'river'), leg(via.id, buyer.id, 'land')]
        with patch.object(game, '_known_routes', return_value=chain):
            self.assertFalse(prices())
            with patch.object(via, 'owner', buyer.owner):
                self.assertEqual(prices(), {'changsha':20})
        with patch.object(buyer, 'owner', 'neutral'):
            self.assertFalse(prices())
        self.assertFalse(market.offers(game, state, state.cities['yamatai']))

    def test_cattle_ai_reserves_and_reads_fresh_quantity(self):
        from remake import agriculture as ag, cattle_market as market
        game = self.cattle_opening().game
        state = game.state
        state.player = 'wu'
        buyer = state.cities['jiangxia']
        books = command_books.remaining(state, buyer.owner)
        with patch.object(market, '_network', wraps=market._network) as scan, ag.reading_duty(game, state):
            self.assertFalse(market.procure(game, state, buyer, 35))  # cheaper source belongs to player
            with patch.object(command_books, 'remaining', return_value=1):
                self.assertFalse(market.procure(game, state, buyer, 36))
            self.assertTrue(market.procure(game, state, buyer, 36))
            self.assertFalse(market.procure(game, state, buyer, 36))
            self.assertEqual(market.demand(game,state,buyer), 0)
            scan.assert_called_once()
        self.assertEqual(command_books.remaining(state, buyer.owner), books-1)
        self.assertEqual(market.remaining(state, 'changsha'), 2)
        self.assertEqual(market.remaining(state, 'lujiang'), 4)

    def test_cattle_paid_ai_farm_and_reentry(self):
        from remake import agriculture as ag, cattle_market as market
        game = self.cattle_opening().game
        state = game.state
        state.player, state.phase = 'wu', 'ai'
        key = 'jiangxia'
        buyer = state.cities[key]
        # Concentrate demand in one low-development town with two orders left.
        state.extension['city_development']['cities'][key].update(population=52000, land=50)
        command_books.spend(state, buyer, 'strategy')
        initial = buyer.gold
        with patch.object(market, 'settle', wraps=market.settle) as sale:
            paid = development.auto_turn(game, state, 'shu', checked_unrest=True)
            self.assertEqual(development.auto_turn(game, state, 'shu', checked_unrest=True), [])
            sale.assert_called_once()
        self.assertEqual(len(paid), 1)
        self.assertEqual(initial-buyer.gold, 36 + paid[0]['gold'])
        self.assertEqual(command_books.remaining(state, 'shu'), 0)
        self.assertEqual(state.extension[ag.FIELD]['projects'][key]['kind'], 'civil')
        self.assertEqual(ag.details(game,state,key)['teams'], 10)

    def test_oxen_shares_after_losses_and_wei_reform(self):
        from remake import agriculture as ag, city_economy
        game = Campaign(Catalog(self.path), record_journal=False)
        state = game._new('wei', 2026)
        key = 'henan'
        city = state.cities[key]
        state.year, state.month = 263, 12
        ag.configure(game, state, ag.HISTORY)
        alone = city_economy.monthly_income(game, key, state)
        self.assertEqual(ag.divide(200, 211, 6), dict(ordinary=200, harvest=11, public=6, retained=5))
        for share in (5,6):
            for percent in (0, 49, 75, 100, 110):
                income = dict(grain=291, _farm=(202,share))
                split = {}
                regular = city_economy._credit_harvest(income, percent, split)
                base = 202*percent//100
                gross = 291*percent//100-base
                self.assertEqual(regular, 202+89*share//10)
                self.assertEqual(income, {'grain':base+gross*share//10})
                self.assertEqual(split['retained']+income['grain'], 291*percent//100)
        with patch.object(game, '_ai_routes', (game.catalog.data, {}), create=True):
            for kind, share in [('civil', 6), ('civil_private', 5)]:
                ag.relinquish(state, key)
                ag.appoint(state, city, kind, None)
                split = {}
                income = city_economy.monthly_income(game, key, state, split=split)
                self.assertEqual(income['grain'], alone['grain'] + split['harvest']*share//10)
                self.assertEqual(ag.details(game,state,key)['tenths'], share)
                self.assertEqual(income, city_economy.monthly_income(game, key, state))
            self.assertNotIn('_farm', income)
            self.assertEqual(ag.rates(game, state, key, (264,1)).gross, ag.natural(game.catalog, key))
        ag.appoint(state, state.cities['yingchuan'], 'military', None)
        ag.appoint(state, state.cities['wei'], 'water', None)
        ag.appoint(state, state.cities['wujun'], 'civil', None)
        census = deepcopy(state.extension['city_development']['cities'])
        state.year, state.month = 264, 1
        with patch.object(game, '_note', wraps=game._note) as note:
            ag.promote(game, state)
            ag.promote(game, state)
            note.assert_called_once()
        self.assertEqual(census, state.extension['city_development']['cities'])
        self.assertNotIn('civil', ag.options(game, state, city))
        self.assertNotIn('civil_private', ag.options(game, state, city))
        self.assertIn('military', ag.options(game, state, city))
        self.assertEqual(set(state.extension[ag.FIELD]['projects']), {'wei','wujun','yingchuan'})
        self.assertNotIn('yingchuan', state.extension[ag.FIELD]['policies'])
        self.assertEqual(ag.details(game, state, 'yingchuan')['office'], '軍屯主將')
        ag.validate(game,state)

    def test_same_turn_farm_forecasts_and_monthly_credits(self):
        from remake import agriculture as ag, city_economy, public_granary
        session = CampaignSession([self.path], record_journal=False)
        session.command('new', dict(faction='observer', seed=2026, agriculture=3, public_granary_version=1), 0)
        game, key = session.game, 'henan'
        state = game.state
        city = state.cities[key]
        with patch.object(game, '_ai_routes', (game.catalog.data, {}), create=True), \
                patch.object(ag, 'rates', wraps=ag.rates) as factor, \
                patch.object(city_economy, '_monthly_base_income', wraps=city_economy._monthly_base_income) as base:
            first = city_economy.monthly_income(game, key, state)
            self.assertEqual(first, city_economy.monthly_income(game, key, state))
            ag.appoint(state, city, 'civil', city.roster.officer_ids[0])
            second = city_economy.monthly_income(game, key, state)
            self.assertGreater(second['grain'], first['grain'])
            self.assertEqual(base.call_count, 2)
            self.assertEqual(factor.call_count, 3)
        from remake import grain_market
        # The existing autumn harvest and domestic bonus have separate deposits
        # after restocking. Compare regular receipts when their ledger closes.
        original = grain_market.restock
        def check_month(game, state, incomes):
            expected = {c.id for c in state.cities.values() if c.owner != 'neutral'}
            self.assertEqual(set(incomes), expected)
            self.assertCountEqual([(c.args[2].id, c.args[3]) for c in pay.call_args_list],
                                  [(key, row['grain']) for key, row in incomes.items()])
            return original(game, state, incomes)
        with patch.object(public_granary, 'credit_crop', wraps=public_granary.credit_crop) as pay, \
                patch.object(grain_market, 'restock', side_effect=check_month) as restock:
            for i in range(3):
                game.command('observe_turn', {}, game.revision)
                if i < 2:
                    pay.assert_not_called()
            restock.assert_called_once()

    def test_land_border_farm_excludes_sea_only_enemies(self):
        from remake import agriculture as ag
        session = CampaignSession([self.path.parent/'249-01.json'], record_journal=False)
        view = session.command('new', dict(faction='wei', seed=2026, agriculture=4), 0)
        game, state = session.game, session.game.state
        self.assertIn('wujun', game.catalog.granary_neighbors['liaodong'])
        self.assertNotIn('front', ag.options(game, state, state.cities['liaodong']))
        key = 'jiujiang'
        self.assertEqual(ag.recommend(game, state, state.cities[key], True), 'front')
        city = view['catalog']['city_development']['cities'][key]
        actor = city['eligible_actors'][0]
        result = session.command('develop_land', dict(city=key, actor=actor, farm='front'), session.revision)
        farm = result['catalog']['city_agriculture'][key]['farming']
        self.assertTrue(farm['active'])
        self.assertEqual(farm['kind'], 'front')
        state = game.state
        for other, _, _ in game.catalog.farm_border_routes[key]:
            if other in state.cities:
                state.cities[other].owner = 'wei'
        self.assertFalse(ag.details(game, state, key)['active'])

    def test_regional_examples_do_not_add_production_or_change_control(self):
        from remake import agriculture as ag
        game = Campaign(Catalog(self.path.parent/'249-01.json'), record_journal=False)
        state = game._new('wei', 2026)
        ag.configure(game, state, ag.HISTORY)
        session = CampaignSession([self.path.parent/'249-01.json'], record_journal=False)
        world = session.game
        world.catalog = session.world_catalog(world.catalog)
        late = world._new('wei', 2026)
        ag.configure(world, late, ag.HISTORY)
        site = late.cities['xiyu']
        self.assertEqual(ag.example(world, late, site), 'loulan')
        self.assertEqual(ag.factor(world, late, site.id), ag.natural(world.catalog, site.id))
        with patch.dict(world.catalog.data, xiyu_station='liuzhong'):
            self.assertIsNone(ag.example(world, late, site))
        site.owner = 'neutral'
        self.assertIsNone(ag.example(world, late, site))
        for place, example in [('wujun', 'piling'), ('hanzhong', 'wei_river'), ('hefei', 'huai'),
                               ('wudu', None), ('fufeng', None)]:
            detail = ag.details(game, state, place)
            self.assertEqual(detail.get('example'), example)
            # The earlier Yellow Sands promotion is independent of the example.
            baseline = detail['natural']
            self.assertEqual(detail['total'], baseline * 102//100 if place == 'hanzhong' else baseline)
            self.assertEqual(ag.factor(game, state, place), detail['total'])
        state.year, state.month = 262, 12
        self.assertEqual(ag.example(game, state, state.cities['wudu']), 'tazhong')
        self.assertEqual(state.cities['fufeng'].owner, 'wei')
        state.extension[ag.FIELD]['mode'] = ag.FARMS
        self.assertIsNone(ag.example(game, state, state.cities['wudu']))

    def test_military_rotations_exclude_active_campaigns_and_count_duty_months(self):
        from remake import agriculture as ag, city_economy
        game = Campaign(Catalog(self.path), record_journal=False)
        state = game._new('wei', 2026)
        ag.configure(game, state, ag.FARMS)
        city = state.cities['henan']
        actor, second = city.roster.officer_ids[:2]
        city.reserves = 8000
        for ident in city.roster.officer_ids:
            state.officers[ident].troops = {actor:1000, second:500}.get(ident, 0)
        ag.appoint(state, city, 'military', None)
        row = state.extension[ag.FIELD]['projects'][city.id]
        base = ag.natural(game.catalog, city.id)
        rng = deepcopy(state.rng)
        with patch.object(city_economy, 'absent_troops', wraps=city_economy.absent_troops) as absent:
            with ag.reading_duty(game, state):
                self.assertEqual(ag.rotation(game, state, city),
                                 dict(garrison=1500, alarm=False, workers=1200, relief=300))
                self.assertEqual(ag.bonus(game, state, city, row, base), 22)
                ag.rotation(game, state, state.cities['wei'])
            absent.assert_called_once()
        marches = state.extension['travel']['marches']
        marches.append(dict(kind='attack', owner='wu', target=city.id, officers=[]))
        self.assertEqual(ag.rotation(game, state, city),
                         dict(garrison=1500, alarm=True, workers=300, relief=1200))
        self.assertEqual(ag.bonus(game, state, city, row, base), 5)
        marches.clear()
        marches.append(dict(kind='attack', owner='wei', target='wujun', officers=[actor]))
        self.assertEqual(ag.rotation(game, state, city)['workers'], 400)
        state.battle = dict(target=city.id, defenders=[dict(id=second)], attackers=[], extended={})
        self.assertEqual(ag.factor(game, state, city.id), base)
        state.battle = None
        marches.clear()
        development_row = state.extension['city_development']['cities'][city.id]
        for month in range(1, 34):
            state.year, state.month = 209 + month//12, 1 + month%12
            ag.settle_service(game, state)
            self.assertEqual(development_row.get('garrison_spirit', 100), max(90, 100-month//3))
            self.assertEqual(row['months'], month%3)
        self.assertEqual(rng, state.rng)
        self.assertEqual((state.officers[actor].troops, city.reserves), (1000, 8000))
        row['months'] = 4
        with self.assertRaises(ValueError):
            ag.validate(game, state)

    def test_farm_calendar_shortages_and_reserve(self):
        from remake import agriculture as ag, grain_dispatch
        game = Campaign(Catalog(self.path), record_journal=False)
        state = game._new('wei', 2026)
        key = 'yingchuan'
        city = state.cities[key]
        state.year, state.month = 196, 9
        ag.configure(game, state, ag.AUTO)
        self.assertFalse(state.extension[ag.FIELD]['policies'])
        state.month = 10
        with patch.object(game, '_note', wraps=game._note) as note:
            ag.promote(game, state)
            ag.promote(game, state)
            note.assert_called_once()
        self.assertEqual(state.extension[ag.FIELD]['policies'], {key:'wei'})
        key = 'henan'
        city = state.cities[key]
        city.reserves = 5000
        officer = city.roster.officer_ids[0]
        for ident in city.roster.officer_ids:
            state.officers[ident].troops = 499 if ident == officer else 0
        self.assertNotIn('military', ag.options(game, state, city))
        city.reserves = 0
        state.officers[officer].troops = 1500
        with patch.object(ag, 'frontier', return_value=True):
            self.assertEqual(ag.recommend(game, state, city, True), 'front')
            ag.appoint(state, city, 'front', None)
            self.assertTrue(ag.details(game, state, key)['active'])
        with patch.object(ag, 'frontier', return_value=False):
            self.assertFalse(ag.details(game, state, key)['active'])
        budget = dict(minimum_export_floor=100, reserved_grain=0, safety_reserve=500,
                      front=False, threatened=False)
        plan = SimpleNamespace(owner='wei', budgets={key:budget})
        context = SimpleNamespace(activity={}, absent_troops=set(), posts={}, assigned=set(),
            policy=lambda *a, **kw: dict(enabled=True, reserve_grain=50, max_grain=5000, max_officers=1,
                                       allow_sea=True, allow_special=False),
            blocker=lambda *a: None, lightest=lambda *a, **kw: 1)
        def donors():
            return grain_dispatch._donors(game, state, plan, coordinated=True, reserve=True, context=context)
        city.grain = 500
        with patch.object(ag, 'factor', return_value=959) as factor:
            self.assertEqual(donors()[1], {key:'source_minimum_reserve'})
            factor.assert_called_once_with(game, state, key)
            city.grain += 1
            self.assertEqual(donors()[0][True,False][0][3], 500)
            state.extension[ag.FIELD]['mode'] = ag.HISTORY
            self.assertEqual(donors()[0][True,False][0][3], 100)
            self.assertIsNone(ag.recommend(game, state, city, True))
            self.assertEqual(factor.call_count, 2)


if __name__ == '__main__':
    unittest.main()

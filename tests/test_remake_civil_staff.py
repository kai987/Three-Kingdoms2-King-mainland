"""Civil staff supplement real local shortages without spending historical IDs."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake import civil_staff as staff
from remake import command_books, diplomacy, payroll
from remake.errors import GameError
from remake.officers import GameRules


class CampaignFixture:
    def __init__(self):
        self.catalog = SimpleNamespace(
            factions={'one': {}, 'two': {}},
            by_id={i: dict(name=f'历史人物{i}') for i in range(1200)},
            rules=GameRules(),
            data=dict(city_profiles={'capital': {'tier': 'giant'}},
                      rules=dict(recruit_officer_gold=60, monthly_gold_income=100,
                                 monthly_grain_income=200),
                      city_income={key: dict(gold=100, grain=200, reserves=100)
                                   for key in ('empty', 'one', 'capital', 'neutral')}))

    def _emit_event(self, state, kind, **values):
        state.events.append(deepcopy(dict(kind=kind, **values)))

    def _free_candidates(self, state, city):
        return state.extension.get('test_free', {}).get(city.id, [])


def fixture():
    game = CampaignFixture()
    officers = {i: SimpleNamespace(alive=True, runtime_id=i, person_id=f'person-{i}',
                                  faction_id='one', tier=0, experience=0, loyalty=90) for i in range(6)}
    cities = {key: SimpleNamespace(id=key, owner='one',
                  roster=SimpleNamespace(officer_ids=ids), gold=1000,
                  grain=1000, reserves=1000, action_used=False)
              for key, ids in [('empty', []), ('one', [0]), ('capital', [1, 2])]}
    cities['neutral'] = SimpleNamespace(id='neutral', owner='neutral',
        roster=SimpleNamespace(officer_ids=[]), gold=1000, grain=1000,
        reserves=1000, action_used=False)
    state = SimpleNamespace(seed=2026, year=190, month=1, day=1, turn=1,
        player='one', phase='city', battle=None, cities=cities, officers=officers,
        rng=SimpleNamespace(state=2026, draws=0), soldiers={'recruited': 0},
        extension={'ended_factions': [], 'travel': {'marches': []}}, events=[])
    command_books.initialize(game, state)
    game.catalog.map_cities = {key: {} for key in cities}
    state.extension['civil_staff'] = staff.empty(game, state)
    return game, state


def advance_month(game, state, count=1):
    absolute = staff.month_index(state) + count
    state.year, month = divmod(absolute, 12)
    state.month = month + 1
    state.day = 1
    state.turn += 3 * count
    for city in state.cities.values():
        city.action_used = False
    command_books.initialize(game, state)


def open_and_hire(game, state, key='empty'):
    staff.synchronize(game, state, opening=True)
    row = state.extension['civil_staff']['cities'][key]
    return staff.hire(game, state, key, row['candidate']['id'], state.cities[key].owner)


class CivilStaffTests(unittest.TestCase):
    def test_identity_validation_cache_isolated_from_records_and_campaign_seeds(self):
        game, state = fixture()
        first = staff._immutable_record(game, state, 17)
        expected = deepcopy(first)
        first['profile']['intellect'] = -1
        self.assertEqual(staff._immutable_record(game, state, 17), expected)
        state.seed += 1
        self.assertNotEqual(staff._immutable_record(game, state, 17), expected)

    def test_opening_empty_city_offer_is_fixed_and_separate_from_every_historical_id(self):
        game, state = fixture()
        history, combat_rng = deepcopy(state.officers), deepcopy(state.rng)
        before = deepcopy(state)
        skeleton = staff.empty(game, state)
        self.assertEqual(state, before)
        self.assertFalse(skeleton['people'])
        self.assertTrue(all(row['candidate'] is None for row in skeleton['cities'].values()))
        state.extension['civil_staff']['next_id'] = 5001
        staff.synchronize(game, state, opening=True)
        pool = state.extension['civil_staff']
        candidate = pool['cities']['empty']['candidate']
        self.assertEqual(candidate['id'], 'clerk-005001')
        self.assertTrue(60 <= candidate['profile']['virtue'] <= 70)
        self.assertTrue(10 <= candidate['profile']['martial_strength'] <= 35)
        self.assertTrue(60 <= candidate['profile']['intellect'] <= 85)
        self.assertIsNone(pool['cities']['one']['candidate'])
        self.assertIsNone(pool['cities']['capital']['candidate'])
        self.assertIsNone(pool['cities']['neutral']['candidate'])
        self.assertEqual(state.officers, history)
        self.assertEqual(state.rng, combat_rng)
        self.assertEqual(pool['rng']['draws'], 0)
        self.assertEqual(state.events[0]['person_ids'], [])
        self.assertEqual(state.events[0]['audience'], 'world')
        frozen = deepcopy(state)
        staff.synchronize(game, state, opening=True)
        self.assertEqual(state, frozen)
        staff.validate(game, state)

    def test_generated_intellect_and_virtue_cover_both_inclusive_bounds(self):
        game, state = fixture()
        before = deepcopy(state)
        profiles = [staff._immutable_record(game, state, number)['profile']
                    for number in range(1, 513)]
        for field, high in (('intellect', 85), ('politics', 85), ('virtue', 70)):
            self.assertEqual({profile[field] for profile in profiles}, set(range(60, high + 1)))
        self.assertEqual(state, before)

    def test_portrait_draw_covers_each_gender_pool_without_changing_existing_identity_inputs(self):
        game, state = fixture()
        before = deepcopy(state)
        seen = {'male': set(), 'female': set()}
        for number in range(1, 513):
            person = staff._immutable_record(game, state, number)
            previous = staff._immutable_record(game, state, number, legacy_portrait=True)
            self.assertEqual({k: v for k, v in person.items() if k not in {'gender', 'portrait'}},
                             {k: v for k, v in previous.items() if k != 'portrait'})
            seen[person['gender']].add(person['portrait'])
        self.assertEqual(seen, dict(male={f'clerk-{n:02d}' for n in range(1, 8)},
                                    female={f'clerk-{n:02d}' for n in range(8, 21)}))
        self.assertEqual(state, before)

    def test_home_roster_tracks_officer_angles_and_retains_previous_draws(self):
        import json
        from pathlib import Path
        from collections import Counter
        from remake import local_staff
        root = Path(__file__).resolve().parents[1] / 'docs/verification'
        officers = json.loads((root/'turn25/officers.json').read_text())
        expected = Counter(p[0] for p in officers.values())
        expected[4] += expected.pop(1)  # Convert front/up reference mass to eye level.
        entries = json.loads((root/'art31/portraits.json').read_text())
        zones = {Path(path).stem: 4 + (x>=10) - (x<=-10) - 3*(y>=10)
                 for path, _, x, y, *_ in entries.values() if path.startswith('court/people/bust/')}
        for path, _, x, y, *_ in entries.values():
            if path.startswith('court/people/bust/clerk-') and abs(x) < 10:
                self.assertLessEqual(y, 0, path)
        game, state = fixture()
        for gender, keys in staff.PORTRAIT_POOLS.items():
            draws = Counter(local_staff.home_face(gender, n) for n in range(10000))
            self.assertEqual(set(draws), set(keys))
            for z in range(6):
                total = sum(n for k, n in draws.items() if zones[k]==z)
                self.assertLess(abs(total/10000 - expected[z]/len(officers)), .01)
            self.assertIsNone(local_staff.home_face(gender, 0, set(keys)))
            self.assertEqual(local_staff.home_face(gender, 42, set(keys[1:])), keys[0])
        for schema in (staff.SCHEMA, staff.PREVIOUS_SCHEMA):
            state.extension['civil_staff']['schema'] = schema
            for n in range(1, 201):
                person = staff._immutable_record(game, state, n)
                self.assertIn(person['portrait'], staff.PREVIOUS_POOLS[person['gender']])

    def test_marching_roster_and_confirmed_near_arrivals_prevent_false_empty_city_offer(self):
        game, state = fixture()
        state.cities['one'].roster.officer_ids.append(3)
        state.extension['travel']['marches'] = [dict(kind='transfer', source='one',
            target='empty', owner='one', officers=[0, 3], arrival_turn=state.turn+3)]
        staff.synchronize(game, state, opening=True)
        rows = staff.view(game, state)['cities']
        self.assertEqual(rows['one']['effective_count'], 2)
        self.assertEqual(rows['empty']['effective_count'], 2)
        self.assertIsNone(rows['one']['candidate'])
        self.assertIsNone(rows['empty']['candidate'])
        self.assertEqual(rows['empty']['occupancy'], 0, 'Arrival forecasts never reserve actual staff slots twice')
        game, state = fixture()
        state.extension['travel']['marches'] = [dict(kind='transfer', source='one',
            target='empty', owner='two', officers=[0], arrival_turn=state.turn+1)]
        staff.synchronize(game, state, opening=True)
        self.assertIsNotNone(staff.view(game, state)['cities']['empty']['candidate'])

    def test_hire_without_officer_actor_is_atomic_and_uses_faction_book_money_and_capacity(self):
        game, state = fixture()
        staff.synchronize(game, state, opening=True)
        city = state.cities['empty']
        candidate = state.extension['civil_staff']['cities']['empty']['candidate']
        for ident, owner, phase, gold in [('wrong', 'one', 'city', 1000),
                                        (candidate['id'], 'two', 'city', 1000),
                                        (candidate['id'], 'one', 'battle', 1000),
                                        (candidate['id'], 'one', 'city', 59)]:
            state.phase, city.gold = phase, gold
            before = deepcopy(state)
            with self.assertRaises(GameError):
                staff.hire(game, state, 'empty', ident, owner)
            self.assertEqual(state, before)
        state.phase, city.gold = 'city', 1000
        capacity = game.catalog.rules.city_officer_capacity
        city.roster.officer_ids = list(range(capacity))
        state.officers.update({i: SimpleNamespace(alive=True) for i in range(capacity)})
        with self.assertRaisesRegex(GameError, '容量'):
            staff.hire(game, state, 'empty', candidate['id'], 'one')
        city.roster.officer_ids.clear()
        historical = deepcopy(state.officers)
        person = staff.hire(game, state, 'empty', candidate['id'], 'one')
        self.assertEqual(city.gold, 940)
        self.assertTrue(city.action_used)
        self.assertEqual(staff.city_count(state, city.id), 1)
        self.assertEqual(staff.city_occupancy(state, city), 1)
        self.assertEqual(person['troops'], 0)
        self.assertEqual(person['experience'], 0)
        self.assertEqual({i:o for i,o in state.officers.items() if type(i) is int}, historical)
        self.assertIn(person['id'], state.officers)
        self.assertEqual(state.officers[person['id']].loyalty, 80)
        self.assertEqual(person['action_turn'], 0)
        with self.assertRaises(GameError):
            staff.hire(game, state, 'empty', candidate['id'], 'one')
        staff.synchronize(game, state)
        staff.validate(game, state)

    def test_exhausted_faction_pool_blocks_hire_atomically_but_rejection_is_free(self):
        game,state=fixture();staff.synchronize(game,state,opening=True)
        candidate=state.extension['civil_staff']['cities']['empty']['candidate']['id']
        for _ in range(command_books.remaining(state,'one')):
            command_books.spend(state,state.cities['capital'],'hire_staff')
        before=deepcopy(state)
        with self.assertRaisesRegex(GameError,'命令書'):
            staff.hire(game,state,'empty',candidate,'one')
        self.assertEqual(state,before,'Budget rejection preserves the offer, money, identity counter and both RNG streams')
        row=staff.view(game,state)['cities']['empty']
        self.assertEqual(row['blocked_reason'],'command_books')
        self.assertFalse(row['can_hire'])
        self.assertTrue(row['can_reject'])
        staff.reject(game,state,'empty',candidate,'one')
        self.assertEqual(state.extension['command_books'],before.extension['command_books'])
        self.assertEqual(state.rng,before.rng)
        self.assertEqual(state.cities,before.cities)
        self.assertIsNone(state.extension['civil_staff']['cities']['empty']['candidate'])
        command_books.validate(game,state)

    def test_two_month_observation_different_probabilities_and_fourth_check_guarantee(self):
        game, state = fixture()
        staff.synchronize(game, state, opening=True)
        with patch.object(staff, '_draw', return_value=99) as draw:
            advance_month(game, state)
            staff.synchronize(game, state, monthly=True)
            self.assertEqual(draw.call_count, 0)
            for _ in range(3):
                advance_month(game, state)
                staff.synchronize(game, state, monthly=True)
            self.assertEqual(draw.call_count, 6, 'Ordinary one-person and large two-person cities each get one monthly roll')
            self.assertIsNone(state.extension['civil_staff']['cities']['one']['candidate'])
            advance_month(game, state)
            staff.synchronize(game, state, monthly=True)
            self.assertEqual(draw.call_count, 6, 'The fourth eligible check is guaranteed without another roll')
        for key in ('one', 'capital'):
            self.assertIsNotNone(state.extension['civil_staff']['cities'][key]['candidate'])
        game, state = fixture()
        staff.synchronize(game, state, opening=True)
        advance_month(game, state, 2)
        with patch.object(staff, '_draw', return_value=50):
            staff.synchronize(game, state, monthly=True)
        self.assertIsNotNone(state.extension['civil_staff']['cities']['one']['candidate'])
        self.assertIsNone(state.extension['civil_staff']['cities']['capital']['candidate'])

    def test_expiry_rejection_and_filled_roster_clear_offer_with_persistent_cooldown(self):
        game, state = fixture()
        staff.synchronize(game, state, opening=True)
        initial = state.extension['civil_staff']['cities']['empty']['candidate']['id']
        advance_month(game, state, 3)
        staff.synchronize(game, state, monthly=True)
        row = state.extension['civil_staff']['cities']['empty']
        self.assertIsNone(row['candidate'])
        self.assertEqual(row['cooldown_until_month'], staff.month_index(state)+3)
        frozen = deepcopy(state)
        staff.synchronize(game, state, monthly=True)
        self.assertEqual(state, frozen)
        advance_month(game, state, 3)
        staff.synchronize(game, state, monthly=True)
        self.assertNotEqual(row['candidate']['id'], initial)
        candidate = row['candidate']['id']
        state.cities['empty'].action_used = True
        gold = state.cities['empty'].gold
        staff.reject(game, state, 'empty', candidate, 'one')
        self.assertTrue(state.cities['empty'].action_used)
        self.assertEqual(state.cities['empty'].gold, gold)
        self.assertIsNone(row['candidate'])
        game, state = fixture()
        staff.synchronize(game, state, opening=True)
        state.cities['empty'].roster.officer_ids = [3, 4]
        staff.synchronize(game, state)
        self.assertIsNone(state.extension['civil_staff']['cities']['empty']['candidate'])
        self.assertEqual(state.events[-1]['details']['reason'], 'filled')

    def test_new_owner_or_new_zero_count_waits_at_least_thirty_days(self):
        game, state = fixture()
        staff.synchronize(game, state, opening=True)
        state.day, state.turn = 11, 2
        state.cities['neutral'].owner = 'one'
        staff.synchronize(game, state)
        self.assertIsNone(state.extension['civil_staff']['cities']['neutral']['candidate'])
        advance_month(game, state)
        staff.synchronize(game, state, monthly=True)
        self.assertIsNone(state.extension['civil_staff']['cities']['neutral']['candidate'])
        advance_month(game, state)
        staff.synchronize(game, state, monthly=True)
        self.assertIsNotNone(state.extension['civil_staff']['cities']['neutral']['candidate'])
        game, state = fixture()
        staff.synchronize(game, state, opening=True)
        state.day, state.turn = 11, 2
        state.officers[0].alive = False
        state.cities['one'].roster.officer_ids.clear()
        staff.synchronize(game, state)
        advance_month(game, state)
        staff.synchronize(game, state, monthly=True)
        self.assertIsNone(state.extension['civil_staff']['cities']['one']['candidate'])
        advance_month(game, state)
        staff.synchronize(game, state, monthly=True)
        self.assertIsNotNone(state.extension['civil_staff']['cities']['one']['candidate'])

    def test_salary_bonus_and_soldier_ledger_are_once_per_month_and_unpaid_staff_pause(self):
        game, state = fixture()
        person = open_and_hire(game, state)
        city = state.cities['empty']
        advance_month(game, state)
        before = (city.gold, city.grain, city.reserves, state.soldiers['recruited'])
        staff.synchronize(game, state, monthly=True)
        field = dict(commerce='gold', farming='grain', recruitment='reserves')[person['specialty']]
        base = dict(gold=100, grain=200, reserves=100)
        bonus = base[field]*(2+person['profile']['intellect']//20)//100
        expected = dict(gold=before[0]-5, grain=before[1]-10, reserves=before[2])
        expected[field] += bonus
        self.assertEqual((city.gold, city.grain, city.reserves), tuple(expected.values()))
        self.assertEqual(state.soldiers['recruited']-before[3], bonus if field == 'reserves' else 0)
        salary = next(row for row in reversed(state.events) if row['kind'] == 'staff_salary')
        self.assertEqual(salary['details']['amount'], 5)
        self.assertEqual(salary['details']['paid'], 5)
        self.assertEqual((salary['details']['grain_amount'], salary['details']['grain_paid']), (10, 10))
        self.assertEqual(salary['details']['counts'], dict(staff=1, total_unpaid=0, cities=1))
        frozen = deepcopy(state)
        staff.synchronize(game, state, monthly=True)
        self.assertEqual(state, frozen)
        advance_month(game, state)
        city.gold = 0
        before = (city.gold, city.grain, city.reserves)
        staff.synchronize(game, state, monthly=True)
        self.assertFalse(person['working'])
        self.assertEqual(person['unpaid_months'], 1)
        self.assertEqual((city.gold, city.grain, city.reserves), (before[0], before[1]-10, before[2]))
        advance_month(game, state)
        city.gold = 5
        staff.synchronize(game, state, monthly=True)
        self.assertTrue(person['working'])
        self.assertEqual(person['unpaid_months'], 0)
        staff.validate(game, state)

    def test_officers_receive_tiered_wages_with_proportional_shortfalls(self):
        game, state = fixture()
        city = state.cities['capital']
        state.officers[2].tier, state.officers[2].experience = 7, 15_000
        city.gold, city.grain = 7, 32
        advance_month(game, state)
        staff.settle_payroll(game, state)
        ledger = state.extension['payroll']['shortfalls']
        self.assertEqual((city.gold, city.grain), (0, 0))
        self.assertEqual((ledger['1']['gold'], ledger['2']['gold']), (5, 10))
        self.assertEqual((ledger['1']['grain'], ledger['2']['grain']), (10, 22))
        self.assertEqual((ledger['1']['gold_paid'], ledger['2']['gold_paid']), (2, 5))
        self.assertEqual((ledger['1']['grain_paid'], ledger['2']['grain_paid']), (10, 22))
        snapshot = deepcopy(state)
        staff.settle_payroll(game, state)
        self.assertEqual(state, snapshot)

    def test_current_ruler_is_exempt_and_payroll_follows_succession(self):
        game, state = fixture()
        city = state.cities['capital']
        state.extension['leaders'] = {'one': 1}
        state.officers[1].experience = 15_000
        city.gold, city.grain = 100, 100
        self.assertEqual(payroll.monthly_due(state, city), dict(gold=5, grain=10))
        advance_month(game, state)
        staff.settle_payroll(game, state)
        self.assertEqual((city.gold, city.grain), (95, 90))

        state.extension['leaders']['one'] = 2
        self.assertEqual(payroll.monthly_due(state, city), dict(gold=10, grain=22))
        advance_month(game, state)
        staff.settle_payroll(game, state)
        self.assertEqual((city.gold, city.grain), (85, 68))

    def test_wage_bands_cover_every_experience_boundary_and_legacy_receipts(self):
        published = payroll.rules()
        self.assertEqual(published['experience_per_band'], 1_000)
        rates = published['officer_wages']
        self.assertEqual(len(rates), 50)
        for band, (gold, grain) in {
            0: (5, 10), 1: (5, 11), 2: (5, 12), 4: (6, 13), 5: (6, 13),
            14: (9, 21), 15: (10, 22), 29: (28, 61), 30: (31, 68), 49: (188, 413),
        }.items():
            self.assertEqual(rates[band], dict(gold=gold, grain=grain))
        for band, expected in enumerate(rates):
            with self.subTest(band=band):
                self.assertEqual(payroll.officer_wage(band * 1_000), expected)
                self.assertEqual(payroll.officer_wage((band + 1) * 1_000 - 1), expected)
                if band:
                    previous = rates[band - 1]
                    self.assertGreaterEqual(expected['gold'], previous['gold'])
                    self.assertGreaterEqual(expected['grain'], previous['grain'])

        game, state = fixture()
        state.officers[0].tier, state.officers[0].experience = 7, 49_999
        city = state.cities['one']
        city.gold, city.grain = 50, 200
        advance_month(game, state)
        staff.settle_payroll(game, state)
        receipt = state.extension[payroll.FIELD]['shortfalls']['0']
        self.assertEqual((receipt['gold'], receipt['grain'], receipt['gold_paid'], receipt['grain_paid']),
                         (188, 413, 50, 200))
        payroll.validate(game, state)
        for old_gold, old_grain in ((11, 22), (30, 60), (48, 97), (128, 256), (26, 57), (12_733, 28_013)):
            receipt.update(gold=old_gold, grain=old_grain, gold_paid=5, grain_paid=10)
            payroll.validate(game, state)

    def test_zero_and_partial_pay_grace_periods_and_immunity(self):
        for gold, grain, first_loss, loss in ((0, 0, 4, 3), (5, 0, 5, 2)):
            with self.subTest(gold=gold):
                game, state = fixture()
                city = state.cities['capital']
                city.roster.officer_ids = list(state.officers)
                state.cities['one'].roster.officer_ids = []
                state.extension.update(leaders={'one': 0},
                    treasury={'cities': {'capital': {'governor': 2}}})
                state.officers[0].person_id = 'san14-candidate-0521'
                state.officers[1].person_id = 'san14-candidate-0500'
                state.officers[3].loyalty = 95
                state.officers[5].loyalty = 2
                for elapsed in range(1, first_loss + 2):
                    if (elapsed - 1) % 3 == 0:
                        advance_month(game, state)
                        city.gold, city.grain = gold * 6, grain * 6
                        staff.settle_payroll(game, state)
                    payroll.finish_turn(game, state)
                    expected = max(0, elapsed - first_loss + 1) * loss
                    self.assertEqual([state.officers[i].loyalty for i in range(6)],
                                     [90, 90, 90, 95, 90 - expected, max(0, 2 - expected)])
                    payroll.validate(game, state)
                    payroll.finish_turn(game, state)
                    self.assertEqual(state.officers[4].loyalty, 90 - expected)
                    state.turn += 1
                city.gold = city.grain = 100
                advance_month(game, state)
                staff.settle_payroll(game, state)
                self.assertNotIn('payroll', state.extension)

    def test_partial_payment_after_stoppage_preserves_the_shortfall_streak(self):
        game, state = fixture()
        city = state.cities['one']
        city.gold = city.grain = 0
        advance_month(game, state)
        staff.settle_payroll(game, state)
        for _ in range(3):
            payroll.finish_turn(game, state)
            state.turn += 1
        advance_month(game, state)
        city.gold = 5
        staff.settle_payroll(game, state)
        payroll.finish_turn(game, state)
        row = state.extension[payroll.FIELD]['shortfalls']['0']
        self.assertEqual((row['turns'], row['stopped_turns'], state.officers[0].loyalty), (4, 0, 90))
        state.turn += 1
        payroll.finish_turn(game, state)
        self.assertEqual(state.officers[0].loyalty, 88)

    def test_generated_person_follows_actual_retreat_not_the_captured_city_owner(self):
        game, state = fixture()
        person = open_and_hire(game, state)
        historical = {i:deepcopy(o) for i,o in state.officers.items() if type(i) is int}
        # A real battle's normal settlement retreats the clerk to a friendly
        # roster before the captured city's new owner is synchronized.
        state.cities['empty'].roster.officer_ids.remove(person['id'])
        state.cities['one'].roster.officer_ids.append(person['id'])
        state.cities['empty'].owner = 'two'
        staff.synchronize(game, state)
        self.assertEqual(person['owner'], 'one')
        self.assertEqual(person['city'], 'one')
        self.assertEqual(staff.view(game, state)['faction_counts'], {'one': 1, 'two': 0})
        self.assertFalse(any(e['kind']=='staff_allegiance' for e in state.events))
        self.assertEqual({i:o for i,o in state.officers.items() if type(i) is int}, historical)
        staff.validate(game, state)

    def test_captured_generated_employee_uses_custody_location_without_a_free_location(self):
        game, state = fixture()
        person = open_and_hire(game, state)
        ident = person['id']
        officer = state.officers[ident]
        state.cities['empty'].roster.officer_ids.remove(ident)
        state.cities['capital'].owner = 'two'
        self.assertTrue(diplomacy.capture(state, officer, city='capital', captor='two', origin='one'))
        officer.faction_id, officer.loyalty = None, 0
        staff.synchronize(game, state, checks=False)
        self.assertEqual((person['city'], person['owner'], person['working']), ('capital', 'neutral', False))
        self.assertNotIn(ident, state.extension.get('free_locations', {}))
        staff.validate(game, state)
        person['city'] = 'empty'
        with self.assertRaisesRegex(ValueError, 'runtime location'):
            staff.validate(game, state)

    def test_players_and_ai_use_same_hire_and_payroll_with_no_remote_event_flood(self):
        game, state = fixture()
        state.cities['empty'].owner = 'two'
        command_books.initialize(game, state)
        state.extension['civil_staff'] = staff.empty(game, state)
        staff.synchronize(game, state, opening=True)
        row = state.extension['civil_staff']['cities']['empty']
        self.assertIsNotNone(row['candidate'])
        self.assertFalse(any(event['city_ids'] == ['empty'] for event in state.events))
        state.phase = 'ai'
        candidate = row['candidate']['id']
        gold = state.cities['empty'].gold
        person = staff.hire(game, state, 'empty', candidate, 'two')
        self.assertEqual(state.cities['empty'].gold, gold-60)
        self.assertEqual(person['owner'], 'two')
        self.assertFalse(state.events)
        advance_month(game, state)
        staff.synchronize(game, state, monthly=True)
        bonus = 2 + person['profile']['intellect'] // 20 if person['specialty'] == 'commerce' else 0
        self.assertEqual(state.cities['empty'].gold, gold - 65 + bonus)
        self.assertFalse(any(event['kind'] == 'staff_salary' for event in state.events))
        staff.validate(game, state)

    def test_views_and_repeated_save_equivalent_state_do_not_consume_any_rng(self):
        game, state = fixture()
        staff.synchronize(game, state, opening=True)
        advance_month(game, state, 2)
        staff.synchronize(game, state, monthly=True)
        self.assertGreater(state.extension['civil_staff']['rng']['draws'], 0)
        self.assertEqual(vars(state.rng), dict(state=2026, draws=0))
        before = deepcopy(state)
        first = staff.view(game, state)
        second = staff.view(game, state)
        self.assertEqual(first, second)
        self.assertEqual(state, before)
        clone = deepcopy(state)
        staff.synchronize(game, clone, monthly=True)
        self.assertEqual(clone, state)
        first['cities']['empty']['candidate']['name'] = 'changed'
        self.assertEqual(state, before)

    def test_arrival_phase_defers_candidate_roll_but_not_once_only_payroll(self):
        game, state = fixture()
        person = open_and_hire(game, state)
        advance_month(game, state, 2)
        state.phase = 'arrivals'
        with patch.object(staff, '_draw', return_value=0) as draw:
            staff.synchronize(game, state, monthly=True)
            self.assertEqual(draw.call_count, 0)
            self.assertEqual(state.extension['civil_staff']['last_payroll_month'], staff.month_index(state))
            self.assertEqual(person['paid_month'], staff.month_index(state))
            self.assertNotEqual(state.extension['civil_staff']['cities']['one']['last_checked_month'], staff.month_index(state))
            state.phase = 'city'
            staff.synchronize(game, state)
            self.assertGreater(draw.call_count, 0)
            self.assertIsNotNone(state.extension['civil_staff']['cities']['one']['candidate'])
            gold = state.cities['empty'].gold
            staff.synchronize(game, state, monthly=True)
            self.assertEqual(state.cities['empty'].gold, gold)
        staff.validate(game, state)

    def test_zero_city_without_history_and_full_historical_guard_are_independent_conditions(self):
        game, state = fixture()
        # A reachable historical free officer cannot prevent the zero-actor
        # city from getting its one opening administrative hire opportunity.
        state.extension['test_free'] = {'empty': [5]}
        staff.synchronize(game, state, opening=True)
        self.assertIsNotNone(state.extension['civil_staff']['cities']['empty']['candidate'])
        person = staff.hire(game, state, 'empty', state.extension['civil_staff']['cities']['empty']['candidate']['id'], 'one')
        state.cities['empty'].action_used = False
        self.assertTrue(staff.view(game, state)['cities']['empty']['can_search'])
        person['working'] = False
        self.assertFalse(staff.view(game, state)['cities']['empty']['can_search'])

    def test_mid_command_ownership_sync_never_runs_monthly_checks_or_payroll(self):
        game, state = fixture()
        person = open_and_hire(game, state)
        advance_month(game, state, 2)
        state.cities['empty'].owner = 'two'
        # Explicit ordinary-person defection accompanies this controlled owner change.
        state.officers[person['id']].faction_id = 'two'
        before_money = {key: city.gold for key, city in state.cities.items()}
        before_random = deepcopy(state.extension['civil_staff']['rng'])
        before_payroll = state.extension['civil_staff']['last_payroll_month']
        staff.synchronize(game, state, monthly=True, checks=False)
        self.assertEqual(person['owner'], 'two')
        self.assertEqual({key: city.gold for key, city in state.cities.items()}, before_money)
        self.assertEqual(state.extension['civil_staff']['rng'], before_random)
        self.assertEqual(state.extension['civil_staff']['last_payroll_month'], before_payroll)
        self.assertIsNone(state.extension['civil_staff']['cities']['one']['candidate'])
        staff.validate(game, state)

    def test_generated_values_identity_noncombat_and_capacity_tampering_are_rejected(self):
        game, state = fixture()
        open_and_hire(game, state)
        staff.synchronize(game, state)
        staff.validate(game, state)
        for change in ('profile', 'troops', 'id', 'owner', 'counter', 'rng', 'fields'):
            bad = deepcopy(state)
            pool = bad.extension['civil_staff']
            person = next(iter(pool['people'].values()))
            if change == 'profile':person['profile']['intellect'] += 1
            elif change == 'troops':person['troops'] = 1
            elif change == 'id':person['id'] = 'san14-candidate-0001'
            elif change == 'owner':person['owner'] = 'two'
            elif change == 'counter':pool['next_id'] = 1
            elif change == 'rng':pool['rng']['state'] = True
            elif change == 'fields':person['hidden'] = True
            with self.subTest(change=change), self.assertRaises(ValueError):
                staff.validate(game, bad)


if __name__ == '__main__':
    unittest.main()

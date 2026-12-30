"""Fixed V307 evidence, signed sums, and real observation boundary transparency."""
from collections import Counter
from contextlib import ExitStack, nullcontext
from copy import deepcopy
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from common import HeadlessCampaign
from v3055_capture import Capture
from v3056_observation import ObservationAttempt
from v307_run import WindowRecorder
from v3071_ai_trace import StrategicTrace
from v3071_cargo import compare_groups, weather_amount
from v3071_credit import credit_ledger, inheritance
from v3071_inputs import ROOT, canonical, rows
from v3071_mechanisms import classify_completion, controlled_wait, historical_waits, patch_effect_gate
from remake import strategic_ai
from remake.errors import GameError

sys.path.insert(0, str(ROOT / 'tests'))
from node_wait_fixture import catalog

FIXTURES = Path(__file__).parent / 'fixtures/v3071'


def recorded_courier():
    return rows(FIXTURES / 'python-06.jsonl')[0]


class AttributionEvidenceTests(unittest.TestCase):
    def test_n2_frozen_rollup_and_ambiguous_identity(self):
        objects = rows(FIXTURES / 'n2-task-loss.jsonl')
        groups = compare_groups(objects)
        self.assertEqual(sum(g['delta'] for g in groups), 946)
        self.assertEqual(Counter(g['category'] for g in groups),
                         {'matched': 25, 'P_only': 5, 'D_only': 4, 'comparison_reference_only': 13})
        self.assertEqual(sum(g['delta'] for g in groups if g['category'] == 'matched'), -133)
        self.assertEqual(sum(g['delta'] == 0 for g in groups if g['category'] == 'matched'), 23)
        self.assertTrue(any(m['id'] != n['id'] for g in groups for m in g['members'] for n in g['members']
                            if m['arm'] == 'P' and n['arm'] == 'D'))
        # Artificial ambiguity checks the branch the real inputs did not exercise.
        pair = [deepcopy(row) for row in objects if row['id'] == 62 and row['arm'] in ('D', 'P')]
        duplicate = dict(next(r for r in pair if r['arm'] == 'P'), id=899, loss=4)
        partial = dict(next(r for r in pair if r['arm'] == 'D'), id=900, semantic_relief_target=None, loss=8)
        group, = compare_groups([*pair, duplicate, partial])
        self.assertEqual(group['category'], 'ambiguous')
        self.assertEqual(group['delta'], 4)

    def test_weather_is_a_component_of_the_actual_posting(self):
        post = dict(before={'grain': 50}, after={'grain': 48})
        weather = dict(grain=50, lost=2, rate=400_000, previous_credit=0, base_loss=1, weather_extra_loss=1)
        self.assertEqual(weather_amount(post, weather, 0), 0)
        with self.assertRaises(ValueError):
            weather_amount(post, dict(weather, weather_extra_loss=2), 0)

    def test_controlled_wait_paid_meal_exact_custody_and_motion(self):
        records = [rows(FIXTURES / name)[0] for name in ('python-06.jsonl', 'rust-02.jsonl')]
        values = [controlled_wait(record) for record in records]
        self.assertEqual(values[0], values[1])
        self.assertEqual((values[0]['expected_tick'], values[0]['actual_tick'], values[0]['original_deadline'],
                         values[0]['received'], values[0]['subsequent_work']), (21, 21, 30, 130, 644_000))
        adversarial = (
            ('decision', 'rescues', records[0]['decision']['rescues'] * 2),
            ('handoff', 'convoy', 77), ('handoff', 'tick', 20), ('handoff', 'tick', 31),
            ('meal', 'owner', 'another'), ('meal', 'missing_grain', 1),
            ('next_meal', 'unit_status', 'returning'), ('next_meal', 'remaining_rations', 134),
            ('next_meal', 'route', ['nanjun', 'nanyang']), ('cargo', 'kind', 'descriptive_only'),
        )
        for section, key, value in adversarial:
            with self.subTest(section=section, key=key):
                draft = deepcopy(records[0])
                draft[section][key] = value
                with self.assertRaises(ValueError):
                    controlled_wait(draft)

    def test_historical_wait_requires_scope_selected_journey_and_unique_ordered_debit(self):
        # Synthetic ordering adapter over measured arithmetic. These integers are
        # test markers, never presented as archived legacy sequence numbers.
        raw = recorded_courier()
        decision = dict(raw['decision'], sequence=10)
        before = dict(raw['meal'], sequence=11)
        after = dict(raw['next_meal'], sequence=16)
        handoff = dict(raw['handoff'], kind='relief_handoff', sequence=13, commit=3)
        post = dict(raw['cargo'], kind='cargo_posting', operation='army_supply', convoy=1,
                    owner='shu', tick=21, sequence=14, commit=3)
        voyage = dict(kind='convoy_grain_daily', phase='outbound', convoy=1, owner='shu',
                      node='nanjun', journey=0, tick=21, commit=3, sequence=12)
        book = dict(unit_kind='march', owner='shu', unit=1, start=0, tick=21,
                    paid=6, bag_after=10, missing_scaled=0, moved=0)
        following = dict(book, tick=22, paid=7, bag_before_meal=140, bag_after=133, moved=644_000)
        track = dict(case='synthetic', arm='D', opening={'units': [
            dict(kind='convoy', id=1, owner='shu', army_target=1, relief={'wait_until': 30})]},
            legacy=[voyage, handoff, post], meals=[(book, before), (following, after)])
        task = dict(identity=['shu', 0, [146], 'nanyang', 'bajun', after['route'], 'transfer'], affected=[decision])
        eval = dict(tasks=[task])
        plus, gaps = historical_waits(track, eval)
        self.assertEqual(len(plus), 1)
        self.assertEqual(gaps, [])
        for change in (
            dict(legacy=[voyage, dict(handoff, arm='P'), post]),
            dict(legacy=[voyage, dict(handoff, case='different'), post]),
            dict(legacy=[dict(voyage, journey=1), handoff, post]),
            dict(legacy=[voyage, handoff, dict(post, sequence=9)]),
            dict(legacy=[voyage, handoff]), dict(legacy=[voyage, handoff, post, dict(post, sequence=15)]),
            dict(meals=[(book, before), (following, dict(after, unit_status='returning'))]),
        ):
            with self.subTest(change=change.keys()):
                plus, gaps = historical_waits(dict(track, **change), eval)
                self.assertEqual(plus, [])
                self.assertEqual(len(gaps), 1)
        plus, gaps = historical_waits(track, dict(tasks=[dict(task, affected=[decision, dict(decision, sequence=9)])]))
        self.assertEqual(plus, [])
        self.assertEqual(len(gaps), 2)

    def test_completion_and_same_case_effect_gate(self):
        def classify(action, **extra):
            return classify_completion(dict(action=action, city='home', **extra),
                                       initial_status='outbound', original_target='home')
        self.assertEqual(classify('entered_battle'), 'physical')
        self.assertEqual(classify('settlement_founded'), 'original_receipt')
        self.assertEqual(classify('city_received', journey_index=0), 'original_receipt')
        self.assertEqual(classify('city_received', journey_index=1), 'return_receipt')
        self.assertEqual(classify('retreat_received'), 'return_receipt')
        old = dict(status='rejected', strict_improvements=[['N2', 'cost', 2, 1]],
                   unresolved=[], regressions=[['N3', 'original', 'missing']])
        evidence = {'N2': {'D': {'verified_returns': [], 'handoff_validated': []}},
                    'N3': {'D': {'verified_returns': [1], 'handoff_validated': []}}}
        result = patch_effect_gate(old, evidence, 'P')
        self.assertEqual(result['status'], 'rejected')
        self.assertEqual(result['qualified_improvement_cases'], [])
        self.assertEqual(result['regressions'], old['regressions'])
        evidence['N2']['D']['handoff_validated'] = [2]
        self.assertEqual(patch_effect_gate(old, evidence, 'P')['qualified_improvement_cases'], ['N2'])

    def test_fractional_credit_and_inherited_rights(self):
        final = dict(before_credit=0, D=5_000_000, charge=941_600_000, units=9416, rate=100_000,
                     paid=189, missing_scaled=0, after_credit=3_400_000, bag_before_meal=2417, bag_after=2228)
        self.assertEqual(credit_ledger([final, None], 0)['terminal_credit'], 3_400_000)
        self.assertEqual(credit_ledger([final, None], 0)['none_days'], 1)
        self.assertEqual(inheritance({'credit_units': 3_400_000}, {'initial_credit': 3_400_000}), 3_400_000)
        with self.assertRaises(ValueError):
            credit_ledger([dict(final, paid=188)], 0)
        with self.assertRaises(ValueError):
            inheritance({'credit_units': 3_400_000}, {'initial_credit': 0})

    def test_live_trace_transparency_and_transaction_failure(self):
        def scenario(observed, reject=False):
            game = HeadlessCampaign(catalog(), record_journal=False)
            game.command('new', dict(faction='observer', seed=2026, army_ration_budget_rules_version=306,
                                     node_refill_rules_version=3062, node_wait_rules_version=307), 0)
            opening_state = game.to_dict()
            output = io.StringIO()
            recorder = WindowRecorder(output, 0)
            capture = Capture(probes={})
            attempt = ObservationAttempt(recorder, capture)
            trace = StrategicTrace(owner='shu', focus={'nanyang', 'nanjun'})
            trace.command = 1
            counts = Counter()
            real_complete = game._complete_turn
            chain = ('reinforce', 'quote', 'army', 'economy_plan', 'provisioned', 'safe')

            def counted(name, original):
                def invoke(*args, **kwargs):
                    counts[name] += 1
                    return original(*args, **kwargs)
                return invoke

            def complete(state):
                counts['complete'] += 1
                if reject:
                    raise GameError('controlled failure after actual strategic branch')
                return real_complete(state)

            with ExitStack() as stack:
                stack.enter_context(recorder.installed())
                stack.enter_context(capture.installed())
                for key in chain:
                    stack.enter_context(patch.object(strategic_ai.StrategicAI, key,
                            counted(key, getattr(strategic_ai.StrategicAI, key))))
                stack.enter_context(patch.object(game, '_complete_turn', complete))
                stack.enter_context(trace.installed() if observed else nullcontext())
                invoke = lambda: attempt.command(game, 'observe_turn', {},
                                                 begin=lambda _: None, commit=lambda _, meal: meal)
                if reject:
                    with self.assertRaisesRegex(GameError, 'controlled failure'):
                        invoke()
                    self.assertEqual(game.to_dict(), opening_state)
                    self.assertTrue(attempt.failure['buffers_cleared'])
                    self.assertFalse(attempt.failure['game_advanced'])
                    self.assertEqual(output.getvalue(), '')
                else:
                    invoke()
            self.assertIsNone(sys.gettrace())
            if observed:
                self.assertTrue(trace.rows)
                saved = canonical(trace.rows)
                game.state.cities['nanyang'].grain += 1
                self.assertEqual(canonical(trace.rows), saved)
                game.state.cities['nanyang'].grain -= 1
            return game.to_dict(), game.export_save(compact=False), output.getvalue(), counts, game.state.turn

        negative = scenario(False)
        positive = scenario(True)
        failed = scenario(True, reject=True)
        self.assertEqual(positive, negative)
        self.assertEqual((positive[-1], failed[-1]), (2, 1))
        self.assertEqual((positive[-2]['complete'], failed[-2]['complete']), (1, 1))
        print('V3071_TRANSPARENCY ' + json.dumps(dict(runners=3, entered=3, committed=2,
              rolled_back=1, failed=1, completed_turns=2, both_pass_call_counts=positive[-2]), sort_keys=True))


if __name__ == '__main__':
    unittest.main()

"""Transaction, immutable binding and fail-closed evidence regressions."""
from collections import Counter
from contextlib import ExitStack, nullcontext
from copy import deepcopy
from io import StringIO
import json
import sys
import unittest
from unittest.mock import patch

from common import TOOL_ROOT

sys.path.insert(0, str(TOOL_ROOT / 'tests'))
from test_remake_domestic_transfer import FIXTURE_SCOPE, dispatch, fixture, persist
from remake import logistics
from remake.errors import GameError
from v3055_capture import Capture
from v3056_observation import ObservationAttempt
from v3072_evidence import spans
from v3072_run import PreservedRecorder
from v3072_trace import ObservationError, registered
from v3073_protocol import config, controlled_event, legacy_binding
from v3073_results import checked_entries, ordered
from v3073_trace import AUTO, EligibilityTrace, brief_march


def exercise(label, *, observed, rejected):
    game, payload = fixture(label, 3073, 4)
    dispatch(game, payload, label)
    before = (game.to_dict(), game.export_save(), game.export_save(compact=True), game.revision)
    stream = StringIO()
    recorder = PreservedRecorder(stream, 0)
    recorder.unsealed = []
    capture = Capture(probes={})
    attempt = ObservationAttempt(recorder, capture)
    trace = EligibilityTrace(config()[2], scope=FIXTURE_SCOPE, anchor=lambda: recorder.sequence)
    original = game._end_turn
    code = {method.__code__: name for name in
            ('auto_dispatch_city','preview','_auto_transfer_city','_present_count','_safe_quote','_rations')
            for method in (getattr(logistics, name),)}
    calls = Counter()
    covered = []
    actual_failure = None

    def count(frame, event, _):
        if event == 'call' and frame.f_code in code:
            calls[code[frame.f_code]] += 1

    def rollback(state, params):
        original(state, params)
        created, = [row for row in state.extension['travel']['marches']
                    if row['source'] == 'xiangyang' and row['kind'] == 'transfer']
        if not created['officers']:
            raise AssertionError('The expected paid action did not take place')
        raise GameError('controlled V3073 fault after paid transfer')

    def checked(number, _):
        if observed:
            coverage = trace.end()
            spans(trace.rows, coverage)
            covered.append(dict(coverage=coverage, calls=deepcopy(trace.calls), spans=deepcopy(trace.rows)))
        return number

    def execute(action, arguments):
        def begin(number):
            controlled_event('entered', label, action=action, turn=game.state.turn)
            if observed:
                trace.begin('controlled', label, number)
        outcome = attempt.command(game, action, arguments, begin=begin, commit=checked)
        controlled_event('committed', label, action=action, turn=game.state.turn)
        return outcome

    with ExitStack() as stack:
        stack.enter_context(recorder.installed())
        stack.enter_context(capture.installed())
        stack.enter_context(trace.installed() if observed else nullcontext())
        if rejected:
            stack.enter_context(patch.object(game, '_end_turn', side_effect=rollback))
        profile = sys.getprofile()
        sys.setprofile(count)
        try:
            execute('end_turn', {})
            if rejected:
                raise AssertionError('The transaction was expected to roll back')
            chosen, = [row for row in game.state.extension['travel']['marches']
                       if row['source'] == 'xiangyang' and row['kind'] == 'transfer']
            if not chosen['officers']:
                raise AssertionError('No official automatic transfer')
            committed_save = game.export_save()
            committed_revision = game.revision
            try:
                game.command('end_turn', {}, before[3])
            except GameError as exc:
                if exc.status != 409:
                    raise
                controlled_event('stale_rejected', label, status=exc.status)
            else:
                raise AssertionError('Repeated request accepted a stale revision')
            if game.export_save() != committed_save or game.revision != committed_revision:
                raise AssertionError('Repeated request mutated the committed result')
            execute('ai', {'turn':game.state.turn})
        except GameError as exc:
            if not rejected or str(exc) != 'controlled V3073 fault after paid transfer':
                raise
            controlled_event('failed', label, position='paid transfer', message=str(exc))
            controlled_event('rolled_back', label, sequence=attempt.failure['command'])
            actual_failure = attempt.failure
        finally:
            sys.setprofile(profile)
    after = (game.to_dict(), game.export_save(), game.export_save(compact=True), game.revision)
    if sys.gettrace() is not None or hasattr(game, '_ai_routes') or recorder.pending is not None or capture.pending is not None:
        raise AssertionError('A transactional cache or hook stayed installed')
    rows = [json.loads(row) for row in stream.getvalue().splitlines()]
    meals = [row for row in rows if row['kind'] == 'unit_meal_settled']
    evidence = dict(world=after, rng=game.to_dict()['rng'], ledger=rows, meals=meals, calls=dict(calls))
    if rejected:
        if (before != after or rows or not actual_failure['buffers_cleared']
                or actual_failure['game_advanced'] or not any('created' in item
                    for row in trace.calls if 'candidate' in row for item in row['transfers'])):
            raise AssertionError('Failed branch lost rollback evidence or leaked committed effects')
    elif not meals:
        raise AssertionError('No actual meal reached the paired trace')
    report = dict(summary=dict(result='rolled_back' if rejected else 'compared', observed=observed,
                              recorder_rows=len(rows), actual_meals=len(meals), counted=dict(calls)),
                  evidence=evidence, coverage=covered, failure=actual_failure)
    if rejected:
        report['failed_sidecar'] = deepcopy(trace.rows)
        report['failed_eligibility'] = deepcopy(trace.calls)
        report['unsealed_events'] = recorder.unsealed
    persist(label, report)
    return report


class DomesticTransferEligibilityEvidenceTests(unittest.TestCase):
    def test_off_legacy_binding_is_fixed_and_sha_mismatch_rejected(self):
        legacy, mapping = legacy_binding()
        registered(legacy)
        self.assertNotEqual(mapping[AUTO]['old_sha256'], mapping[AUTO]['new_sha256'])
        self.assertGreater(mapping[AUTO]['markers']['1206'], 1206)
        self.assertEqual(mapping['remake.transport_capacity.dispatch_blocker']['markers']['110'], 110)
        invalid = deepcopy(legacy)
        for spec in invalid['observers']:
            if spec['qualname'] == 'auto_dispatch_city':
                spec['sha256'] = mapping[AUTO]['old_sha256']
                # Put it first to force verification against the stale byte identity.
                invalid['observers'] = [spec] + [item for item in invalid['observers'] if item is not spec]
                break
        with self.assertRaisesRegex(ObservationError, 'Source changed'):
            registered(invalid)

    def test_transparent_actual_paid_turn_and_rejected_turn(self):
        quiet = exercise('transaction-quiet', observed=False, rejected=False)
        tracked = exercise('transaction-traced', observed=True, rejected=False)
        self.assertEqual(quiet['evidence'], tracked['evidence'])
        self.assertTrue(any('candidate' in row and row['result']['value']
                            for row in tracked['coverage'][0]['calls']))
        discarded = exercise('transaction-rollback', observed=True, rejected=True)
        self.assertFalse(discarded['evidence']['ledger'])
        self.assertTrue(discarded['unsealed_events'])

    def test_queue_snapshot_preserves_actual_mutable_inputs(self):
        row = dict(id=1, owner='shu', source='xiangyang', target='nanjun', officers=[41],
                   kind='transfer', departure_turn=1, arrival_turn=2, departure_troops={'41':100},
                   quote={'path':['xiangyang','nanjun']}, supply={'start_tick':0,'loaded':7})
        copy = brief_march(row)
        row['officers'].clear()
        row['departure_troops']['41'] = 0
        row['quote']['path'].append('unrelated')
        self.assertEqual((copy['officers'],copy['departure_troops'],copy['path']),
                         ([41],{'41':100},['xiangyang','nanjun']))

    def test_ordered_actual_and_missing_global_coverage_fail_closed(self):
        with self.assertRaises(ValueError):
            ordered([],65,'sequence')
        with self.assertRaises(ValueError):
            ordered([dict(sequence=10,commit=65),dict(sequence=12,commit=65)],65,'sequence')
        self.assertEqual(ordered([dict(sequence=10,commit=65)],65,'sequence')[0]['sequence'],10)
        with self.assertRaises(ValueError):
            checked_entries([],dict(eligibility_counts={AUTO+':entered':1}, eligibility_registered=[]),[])

"""V3072 strict evidence tests with synthetic fixtures and no historical advancement."""
from collections import Counter
from contextlib import ExitStack, nullcontext
from hashlib import sha256
from importlib import import_module
from inspect import getsourcelines
from io import StringIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from common import HeadlessCampaign, TOOL_ROOT
from remake import logistics, market_pricing, regional_market, regional_procurement, transport_capacity
from remake.errors import GameError
from v3055_capture import Capture
from v3056_observation import ObservationAttempt
from v305_observe import strategy
from v3071_inputs import canonical
from v3072_evidence import Advancement, child_spans, compare_command, config, edge_status, encode_rows, save_mirror, spans
from v3072_run import PreservedRecorder
from v3072_trace import Trace

FIXTURE_SCOPE = dict(owner='shu', source='xiangyang', target='nanjun', purchase_target='nanjun', officers=[])
TESTS = TOOL_ROOT / 'tests'


def live_fixture_protocol():
    """Bind the synthetic regression to the checked-out engine, never to a historical run."""
    frozen, _ = config()
    markers = {
        'remake.logistics.auto_dispatch_city': "if reason=='no_surplus':",
        'remake.transport_capacity.dispatch_blocker': "return 'already_dispatched'",
    }
    observers, branch_lines = [], {}
    for spec in frozen['observers']:
        function = import_module(spec['module'])
        for part in spec['qualname'].split('.'):
            function = getattr(function, part)
        code = function.__code__
        lines, start = getsourcelines(function)
        name = f"{spec['module']}.{spec['qualname']}"
        source = Path(code.co_filename)
        if source.resolve() != (TOOL_ROOT / spec['file']).resolve():
            raise AssertionError(f'Unexpected fixture source for {name}: {source}')
        rows = {}
        if name in markers:
            line, = (number for number, row in enumerate(lines, start) if row.strip() == markers[name])
            branch_lines[name] = line
            rows[str(line)] = dict(statement=markers[name], locals=[])
        observers.append(dict(spec, sha256=sha256(source.read_bytes()).hexdigest(),
                              first=code.co_firstlineno, markers=rows))
    return dict(observers=observers), branch_lines


def fixture():
    # Importing the registered CI module must not open a campaign.
    sys.path.insert(0, str(TESTS))
    try:
        from campaign_fixtures import controlled_catalog
    finally:
        sys.path.pop(0)
    catalog = controlled_catalog()
    catalog.data['initial_owners']['nanjun'] = 'shu'
    game = HeadlessCampaign(catalog, record_journal=False)
    with market_pricing.experiment(market_pricing.PROCUREMENT):
        game.command('new', dict(faction='observer', seed=4059, difficulty='normal'), 0)
    state = game.state
    source = state.cities[FIXTURE_SCOPE['source']]
    target = state.cities[FIXTURE_SCOPE['target']]
    state.extension['logistics']['cities'][source.id]['policy'].update(
        enabled=True, target_city=target.id, target_officers=10, reserve_officers=0,
        reserve_grain=0, reserve_gold=0, reserve_reserves=0, target_grain=0, target_gold=0, target_reserves=0)
    return game


def labeled(index, suffix):
    return [span for span in index.values() if span['call']['function'].endswith('.'+suffix)]


def control_run(protocol, observer, reject, count, *, capture_factory=lambda: Capture(probes={})):
    count('runners')
    game = fixture()
    source = game.state.cities[FIXTURE_SCOPE['source']]
    target = game.state.cities[FIXTURE_SCOPE['target']]
    escort = next(key for key in source.roster.officer_ids if key != game.state.extension['leaders']['shu'])
    count('service_calls')
    game._queue_march(game.state, source, target, [escort], 'transfer', 'land')
    opening = game.to_dict()
    stream = StringIO()
    recorder = PreservedRecorder(stream, 0)
    recorder.unsealed = []
    capture = capture_factory()
    attempt = ObservationAttempt(recorder, capture)
    trace = Trace(protocol, scope=FIXTURE_SCOPE, anchor=lambda: recorder.sequence)
    expected = {(m, name, line) for m, name, line in trace.table}
    calls = Counter()

    def profile(frame, event, _):
        if event == 'call':
            code = frame.f_code
            key = frame.f_globals.get('__name__'), code.co_qualname, code.co_firstlineno
            if key in expected:
                calls['.'.join(key[:2])] += 1

    complete = game._complete_turn

    def controlled_failure(state):
        if reject:
            raise GameError('controlled rollback after the actual AI phase')
        return complete(state)

    def begin(_):
        count('entered')

    failure = None
    meal = []
    coverage = None
    with ExitStack() as stack:
        stack.enter_context(recorder.installed())
        stack.enter_context(capture.installed())
        stack.enter_context(strategy(211))
        stack.enter_context(patch.object(game, '_complete_turn', controlled_failure))
        stack.enter_context(trace.installed() if observer else nullcontext())
        if observer:
            trace.begin('controlled', 'observer', 1)
        before = sys.getprofile()
        try:
            sys.setprofile(profile)
            meal = attempt.command(game, 'observe_turn', {}, begin=begin, commit=lambda _, actual: actual)
        except GameError as exc:
            if not reject or str(exc) != 'controlled rollback after the actual AI phase':
                raise
            failure = attempt.failure
            count('rolled_back')
        else:
            count('committed')
        finally:
            sys.setprofile(before)
        if observer:
            coverage = trace.end()
    count('observer_uninstalled')
    if reject:
        if not failure or failure['game_advanced'] or not failure['buffers_cleared'] or game.to_dict() != opening:
            raise AssertionError('Failed to reproduce the real command rollback')
    assert sys.gettrace() is None and recorder.pending is None and capture.pending is None
    if coverage:
        spans(trace.rows, coverage)
        immutable = canonical(trace.rows)
        source = game.state.cities[FIXTURE_SCOPE['source']]
        source.grain += 1
        assert canonical(trace.rows) == immutable
        source.grain -= 1
    result = dict(state=game.to_dict(), save=game.export_save(compact=True), rng=game.to_dict()['rng'],
                  events=stream.getvalue(), meals=meal, calls=dict(calls), failure=failure)
    return result, coverage


def control_services(protocol, count):
    count('runners')
    game = fixture()
    state = game.state
    owner = FIXTURE_SCOPE['owner']
    source = state.cities[FIXTURE_SCOPE['source']]
    target = state.cities[FIXTURE_SCOPE['target']]
    state.phase = 'ai'
    trace = Trace(protocol, scope=FIXTURE_SCOPE)

    def do(service, *args, **kwargs):
        count('service_calls')
        return service(*args, **kwargs)

    with trace.installed():
        trace.begin('controlled', 'services', 1)
        planner = regional_procurement.Planner(game, state, owner, automatic=True)
        do(planner.options, target, 2000, deadline=60)
        do(planner.options, source, 2000, deadline=30)
        do(logistics.auto_dispatch_city, game, state, source.id)
        game.state.extension['logistics']['cities'][source.id]['last_dispatch_turn'] = state.turn
        do(logistics.auto_dispatch_city, game, state, source.id)
        try:
            do(game._queue_march, state, source, target, [], 'transfer')
        except GameError:
            count('expected_service_errors')
        else:
            raise AssertionError('Illegal empty formation was accepted')
        coverage = trace.end()
    assert sys.gettrace() is None
    return spans(trace.rows, coverage), coverage


class DomesticTransferEvidenceTests(unittest.TestCase):
    def test_live_commands_preserve_world_save_rng_order_and_call_counts_after_rollback(self):
        protocol, _ = live_fixture_protocol()
        quiet, _ = control_run(protocol, False, False, lambda _: None)
        observed, covered = control_run(protocol, True, False, lambda _: None)
        rejected, failed = control_run(protocol, True, True, lambda _: None)
        self.assertEqual(quiet, observed)
        self.assertTrue(covered['counts']['remake.domestic.finish_faction_turn:entered'])
        self.assertTrue(failed['counts']['remake.strategic_ai.run:entered'])
        self.assertTrue(rejected['failure']['buffers_cleared'])
        self.assertEqual(rejected['events'], '')

    def test_real_services_scope_parent_short_circuit_and_exception(self):
        protocol, branch_lines = live_fixture_protocol()
        index, covered = control_services(protocol, lambda _: None)
        options = labeled(index, 'Planner.options')
        self.assertEqual([r['call']['params']['target']['id'] for r in options], ['nanjun', 'xiangyang'])
        self.assertEqual([r['call']['planner']['owner'] for r in options], ['shu', 'shu'])
        first, second = labeled(index, 'auto_dispatch_city')
        quote, = child_spans(index, first, 'remake.logistics.preview')
        self.assertEqual(quote['returned']['value'], [None, 'no_surplus'])
        transfer, = child_spans(index, first, 'remake.logistics._auto_transfer_city')
        self.assertTrue(transfer['returned']['value'])
        queue, = child_spans(index, transfer, 'remake.travel.TravelCampaign._queue_march')
        self.assertEqual(queue['returned']['outcome'], 'normal')
        self.assertIsNone(queue['returned']['value'])
        self.assertEqual(labeled(index, 'TravelCampaign._queue_march')[-1]['returned']['outcome'], 'exception')
        self.assertFalse(second['returned']['value'])
        limited, = child_spans(index, second, 'remake.logistics.preview')
        self.assertEqual(limited['returned']['value'], [None, 'already_dispatched'])
        blocker, = child_spans(index, limited, 'remake.transport_capacity.dispatch_blocker')
        self.assertEqual(edge_status(index, covered, blocker, 'remake.transport_capacity.active_count',
                                     skipped_markers=(branch_lines['remake.transport_capacity.dispatch_blocker'],)), 'not_called')
        self.assertEqual(edge_status(index, covered, second, 'remake.logistics._auto_transfer_city',
                                     skipped_markers=(branch_lines['remake.logistics.auto_dispatch_city'],)), 'not_called')
        self.assertEqual(edge_status(index, covered, second, 'remake.logistics._auto_transfer_city'), 'not_observed')
        self.assertEqual(edge_status(index, dict(covered, failure='write'), second,
                                     'remake.logistics._auto_transfer_city'), 'instrumentation_failed')

    def test_replayed_mirror_must_exist_and_match_arm_command_order_state_and_rng(self):
        arm = type('Original', (), {})()
        arm.arm = 'P'
        expected = [dict(commit=65, id=1), dict(commit=65, id=2)]
        arm.window = lambda label, command: expected
        arm.stream_ids = dict(events={'bytes': 9}, **{'actual-meals': {'bytes': 8}})
        arm.receipts = {65: dict(index=65, state='original', rng={'state': 8, 'draws': 12})}
        receipt = arm.receipts[65]
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            self.assertEqual(compare_command(folder, arm, 65, receipt)['status'], 'blocked')
            save_mirror(folder/'events.jsonl.gz', encode_rows(expected))
            path = folder/'actual-meals.jsonl.gz'
            for altered in (list(reversed(expected)), [dict(commit=66, id=1), expected[1]], []):
                save_mirror(path, encode_rows(altered))
                result = compare_command(folder, arm, 65, receipt)
                self.assertEqual(result['status'], 'failed')
                self.assertIn('first_difference', result['streams']['actual-meals'])
                path.unlink()
            save_mirror(path, encode_rows(expected))
            self.assertEqual(compare_command(folder, arm, 65, receipt)['status'], 'passed')
            self.assertEqual(compare_command(folder, arm, 65, dict(receipt, rng={'state': 9, 'draws': 12}))['status'],
                             'failed')
            self.assertEqual(compare_command(folder, arm, 65, dict(receipt, state='other arm'))['status'], 'failed')

    def test_shared_history_budget_keeps_failed_output_and_rejects_a_second_retry(self):
        protocol, _ = config()
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            with Advancement(path, protocol).locked() as first:
                first.start('P', 'original-producer')
                for index in range(65, 69):
                    first.enter(index)
                    first.append('committed')
                failed = first.append('failed', category='technical')
            with Advancement(path, protocol).locked() as second:
                with self.assertRaisesRegex(ValueError, 'already attempted'):
                    second.start('P', 'next-producer')
                retry = dict(reason='sink failure after commit', revision_summary='recovered sink',
                             failed_invocation=failed['invocation'])
                second.start('P', 'next-producer', retry)
                for index in range(65, 69):
                    second.enter(index)
                with self.assertRaisesRegex(ValueError, 'exact ordered budget'):
                    second.enter(69)
            with Advancement(path, protocol).locked() as last:
                last.start('D', 'original-producer')
                for index in range(65, 69):
                    last.enter(index)
                last.append('failed', category='technical')
                with self.assertRaisesRegex(ValueError, 'retry already used'):
                    last.start('D', 'next-producer', dict(retry, failed_invocation=last.invocation))
                ledger = last.all()
            self.assertEqual(sum(row['phase'] == 'entered' for row in ledger), 12)
            self.assertEqual(sum(row['phase'] == 'committed' for row in ledger), 4)
            self.assertEqual(sum(row['phase'] == 'sealed' for row in ledger), 0)

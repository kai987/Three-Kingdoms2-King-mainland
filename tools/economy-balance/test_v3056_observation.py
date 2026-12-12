"""Exercise the attached Capture/Recorder/PublishedMeasurements composition."""
from copy import deepcopy
import io
import json
import sys
from types import SimpleNamespace
import unittest

from v3055_capture import Capture, TOOL_ID
from v3056_observation import ObservationAttempt, observer_receipt
from v3056_replay import BrokenOutput, OutputInterrupted
from v3056_quotes import Quotes, TOOL
from v305_observe import Recorder
from remake import march_supply
from remake.errors import GameError


class CampaignFixture:
    def __init__(self, recorder):
        self.recorder = recorder
        self.state = SimpleNamespace(turn=10, year=208, month=10, day=1, phase='city',
            cities={}, extension={'travel': {'marches': []}, 'logistics': {'convoys': [], 'receipts': {}}})
        self.revision = 1
        self.calls = 0

    def command(self, action, payload, revision):
        self.calls += 1
        army = self.recorder.armies
        state = deepcopy(self.state)
        state.turn += 1
        if payload.get('update'):
            entry = army.open[17]
            entry.update(23, 134, revised=True, tick=112)
            entry.deliver(9, 114, 'city', 'xindu')
            army.finish(17, 118)
            self.recorder.planning_seen.add((10, 17, 134, 23))
            self.recorder.weather('travel', dict(unit_kind='convoy', unit_id=9, tick=112,
                                                 normal_cargo_weight=1, extra_grain=2, delay=0))
        else:
            army.open_episode(17, 'wei', 100, 120, 20)
            state.extension['travel']['marches'] = [dict(id=17, owner='wei', officers=[1], status='outbound',
                quote=dict(path=['xindu', 'danyang'], routes=[]), supply=dict(retreat_requested=False,
                    route_days=0, clock_tick=100, remaining=9, shortage_days=0, lost=0, consumed=0))]
        if payload.get('reject'):
            raise GameError('rejected after actual observer callbacks')
        self.state = state
        self.revision += 1


def composition():
    stream = io.StringIO()
    record = Recorder(stream)
    trace = Capture(probes={})
    return stream, record, trace, CampaignFixture(record), ObservationAttempt(record, trace)


def advance(attempt, game, **payload):
    return attempt.command(game, 'observe_turn', payload, begin=lambda _: None, commit=lambda _, rows: rows)


class ObservationEvidenceTests(unittest.TestCase):
    def test_new_request_rejection_invalidates_complete_composition(self):
        stream, record, trace, game, attempt = composition()
        before = game.state
        with record.installed(), trace.installed():
            with self.assertRaisesRegex(GameError, 'actual observer callbacks'):
                advance(attempt, game, reject=True)
            self.assertEqual(record.armies.serial[17], 1)
            self.assertIn(17, record.armies.open)
            self.assertIs(game.state, before)
            self.assertEqual(game.revision, 1)
            self.assertEqual(stream.getvalue(), '')
            self.assertTrue(attempt.failure['buffers_cleared'])
            with self.assertRaisesRegex(RuntimeError, 'rebuild from a verified boundary'):
                advance(attempt, game)
            with self.assertRaisesRegex(RuntimeError, 'rebuild from a verified boundary'), record.installed():
                self.fail('invalidated Recorder reinstalled')
        self.assertEqual(game.calls, 1)
        stream, record, trace, game, attempt = composition()
        with record.installed(), trace.installed():
            advance(attempt, game)
        rows = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual([r['episode'] for r in rows if r['kind']=='military_request_opened'], ['17:1'])

    def test_existing_episode_mutation_can_only_recover_from_clean_prefix(self):
        def run(reject):
            stream, record, trace, game, attempt = composition()
            with record.installed(), trace.installed():
                advance(attempt, game)
                before = observer_receipt(record)
                committed = stream.getvalue()
                if reject:
                    with self.assertRaisesRegex(GameError, 'actual observer callbacks'):
                        advance(attempt, game, reject=True, update=True)
                    self.assertEqual(stream.getvalue(), committed)
                    self.assertEqual(game.state.turn, 11)
                    self.assertFalse(attempt.failure['game_advanced'])
                    self.assertNotEqual(observer_receipt(record), before)
                    self.assertNotIn(17, record.armies.open)
                    self.assertEqual(record.armies.episodes[-1]['actual_deliveries'][0]['credited'], 9)
                    self.assertTrue(record.planning_seen)
                    self.assertTrue(record.weather_costs)
                    return
                advance(attempt, game, update=True)
                advance(attempt, game)
                return stream.getvalue(), observer_receipt(record), game.state, game.revision
        run(True)
        self.assertEqual(run(False), run(False))

    def test_partial_legacy_and_diagnostic_writes_fail_stop_after_game_commit(self):
        for legacy in (True, False):
            with self.subTest(legacy=legacy):
                stream, record, trace, game, attempt = composition()
                partial = BrokenOutput(stream)
                if legacy:
                    record.stream = partial
                def commit(number, rows):
                    partial.write('{"first":1}\n')
                    partial.write('{"second":2}\n')
                with record.installed(), trace.installed():
                    with self.assertRaisesRegex(OutputInterrupted, 'partial evidence'):
                        attempt.command(game, 'observe_turn', {}, begin=lambda _: None, commit=commit)
                    with self.assertRaisesRegex(RuntimeError, 'rebuild from a verified boundary'):
                        advance(attempt, game)
                self.assertEqual(game.calls, 1)
                self.assertEqual(game.revision, 2)
                self.assertEqual(attempt.completed, 0)
                self.assertTrue(attempt.failure['game_advanced'])
                self.assertTrue(attempt.failure['buffers_cleared'])
                self.assertGreater(partial.partial_bytes, 0)

    def test_live_forecast_hook_records_options_and_cache_outcomes(self):
        from remake import winter_forecast, winter_weather

        flags = {'exceptional_cold_wave': False, 'spring_cold_exposure': True}
        state = SimpleNamespace(year=227, month=1, day=1, turn=1, phase='ai',
                                extension={winter_weather.POOL: {'options': flags, 'stage': 5}})
        trace = Quotes(recording=True)
        winter_forecast._route.cache_clear()
        self.addCleanup(winter_forecast._route.cache_clear)
        with trace.installed(lambda: 0):
            # Scope a real forecast to this frame without issuing a support order.
            trace.active[id(sys._getframe())] = ('support', 0, {})
            for _ in range(2):
                winter_forecast.estimate(None, state, {'routes': [], 'path': []})
        inputs = [r for r in trace.rows if r.get('site') == 'cache_inputs']
        results = [r for r in trace.rows if r.get('site') == 'cache_result']
        self.assertEqual([r['options'] for r in inputs], [flags, flags])
        self.assertEqual([r['cache'] for r in results],
                         [dict(hits=0, misses=1), dict(hits=1, misses=0)])
        self.assertEqual(results[0]['projection'], results[1]['projection'])

    def test_real_hook_lifetime_on_success_and_failure(self):
        original = march_supply.advance_unit
        for fail in (True, False):
            _, record, trace, game, attempt = composition()
            try:
                with record.installed(), trace.installed(), Quotes(recording=True).installed(lambda: record.sequence):
                    self.assertIsNot(march_supply.advance_unit, original)
                    self.assertIsNotNone(sys.monitoring.get_tool(TOOL))
                    advance(attempt, game, reject=fail)
            except GameError:
                self.assertTrue(fail)
            else:
                self.assertFalse(fail)
            self.assertIs(march_supply.advance_unit, original)
            self.assertIsNone(sys.monitoring.get_tool(TOOL_ID))
            self.assertIsNone(sys.monitoring.get_tool(TOOL))

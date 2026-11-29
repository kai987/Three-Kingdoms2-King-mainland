"""Replay only the frozen V3056 acceptance windows and isolate incomplete attempts."""
from argparse import ArgumentParser
from contextlib import ExitStack
from datetime import datetime, timezone
import gzip
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
from time import monotonic, process_time
from types import ModuleType
from unittest.mock import patch

from common import ROOT, TOOL_ROOT, to_json
from remake.campaign import GameError, digest
from v3052_probe import command_row, frozen, open_game
from v3055_capture import Capture, TOOL_ID
from v3055_replay import OriginalStream, open_pack
from v3056_observation import ObservationAttempt, canonical, observer_receipt, world_position
from v3056_quotes import Quotes, TOOL
from v305_observe import Recorder, identity, strategy
from v305_verify import check, read_json, sha

PLAN = TOOL_ROOT / 'docs/transport-safety-v3056/plan.json'
INPUTS = ('opening.save.json.gz', 'command-hashes.json', 'identity.json', 'execution.json', 'events.jsonl.gz')


class OutputInterrupted(OSError):
    pass


class ValidationRejected(GameError):
    pass


class BrokenOutput:
    """Forward a full event then persist a fragment of the next genuine event."""
    def __init__(self, stream, *, forwarded=None):
        self.stream = stream
        self.forwarded = forwarded
        self.writes = 0
        self.partial_bytes = 0

    def write(self, line):
        self.writes += 1
        if self.writes == 2:
            fragment = line[:max(1, len(line)//3)]
            self.stream.write(fragment)
            self.partial_bytes = len(fragment.encode('utf-8'))
            self.stream.flush()
            raise OutputInterrupted('injected failure after a partial evidence row')
        self.stream.write(line)
        if self.forwarded is not None:
            self.forwarded.write(line)


def reference_recorder(base, sink):
    """Run the immutable V3055 implementation for a successful reference."""
    path = 'tools/economy-balance/v305_observe.py'
    code = subprocess.check_output(['git', 'show', f'{base}:{path}'], cwd=TOOL_ROOT)
    old = ModuleType('v3055_reference_recorder')
    exec(compile(code, f'{base}:{path}', 'exec'), vars(old))
    class ReferenceRecorder(old.Recorder):
        invalidated = False
        require_usable = Recorder.require_usable
        invalidate = Recorder.invalidate

    return ReferenceRecorder(sink)


def stream_position(sink):
    active = sink.active
    return dict(events=sink.events, logical_sha256=sink.stream_hash.hexdigest(),
                raw_sha256=sink.archive_hash.hexdigest(),
                encoding_only_differences=sink.encoding_only_differences,
                active=None if active is None else {'command': active[0], 'events': active[2]})


def same_observer(before, after):
    return {group: sorted(key for key in fields if fields[key] != before[group][key])
            for group, fields in after.items()}


def version_identity(plan, archive, arm, raw, runtime):
    check(runtime['host']['backend']=='rust' and platform.machine()=='arm64'
          and sys.version_info[:2]==(3,13) and os.environ.get('PYTHONHASHSEED')=='0',
          runtime['host'])
    check(all(runtime[key+'_tree']==value for key,value in plan['engine_tree'].items()), runtime)
    check(sha(archive/plan['protocol'])==plan['protocol_sha256'], plan['protocol'])
    for path, value in plan['game_inputs'].items():
        check(sha(ROOT/path)==value, path)
    historical, execution = (read_json(raw/name) for name in ('identity.json', 'execution.json'))
    case = historical['case']
    check(historical['source']['source']==plan['historical_execution'] and execution['source']==historical['source'],
          (arm, 'historical execution identity'))
    check(case['id']==plan['input_packs'][arm]['replay_case'] and case['group']==arm
          and case['strategy']==plan['strategy'] and case['seed']==plan['seed'], case)
    check(all(historical['source'][key+'_tree']==value for key,value in plan['engine_tree'].items()), case)
    native = ROOT/'build/march-core/libmarch_core.dylib'
    native_hash = sha(native)
    check(native_hash==plan['native_library_sha256'], ('native digest', native_hash))
    if execution.get('native_library_sha256'):
        check(native_hash==execution['native_library_sha256'], 'historical native identity')
    return historical, native_hash, execution.get('native_library_sha256')


def run(archive, output, case_id):
    started = datetime.now(timezone.utc).isoformat()
    wall, cpu = monotonic(), process_time()
    plan, protocol = frozen(PLAN)
    runtime = identity()
    case = plan['attempts'][case_id]
    arm = case['arm']
    pack = plan['input_packs'][arm]
    output.mkdir(parents=True, exist_ok=False)
    raw = output/'inputs'/pack['replay_case']
    raw.mkdir(parents=True)
    prior_path = archive/f'v3055/summary/replays/{arm}-off.json'
    check(sha(prior_path)==plan['v3055_controls_sha256'][arm], prior_path)
    prior = read_json(prior_path)
    results = []
    receipts = {}
    attempt = trace = quote = fault = None
    failure = None
    fault_checks = {}
    attempted = 0
    with open_pack(archive, pack, raw, INPUTS) as inputs, strategy(plan['strategy']):
        historical, native, archived_native = version_identity(plan, archive, arm, raw, runtime)
        expected = read_json(raw/'command-hashes.json')
        check(len(expected)==72 and len(prior['commands'])==len(expected), arm)
        game = open_game(plan['scenario'], raw/'opening.save.json.gz')
        check(game.state.player=='observer' and game.state.turn==1 and game.revision==1, world_position(game))
        for key, value in historical['initial_versions'].items():
            check(game.state.extension.get(key)==value, (arm, key, value))
        check(game.state.extension['route_safety_mode']==plan['arms'][arm], arm)
        original_validate = game.validate
        before_target = None
        try:
            with ExitStack() as stack:
                original = stack.enter_context(gzip.open(raw/'events.jsonl.gz', 'rt', encoding='utf-8'))
                sink = OriginalStream(original)
                record = reference_recorder(plan['developer_base'], sink) if case.get('reference') else Recorder(sink)
                trace = Capture(count_only=True)
                quote = Quotes(recording=case['recording'])
                attempt = ObservationAttempt(record, trace)
                stack.enter_context(record.installed())
                stack.enter_context(trace.installed())
                if case['recording']:
                    diagnostic = stack.enter_context(gzip.open(output/'quotes.jsonl.gz', 'wt',
                        encoding='utf-8', compresslevel=3))
                else:
                    diagnostic = None

                def late_rejection(candidate):
                    original_validate(candidate)
                    # Real successful validation, still before assignment to self.state.
                    fault_checks['changed_observers'] = same_observer(before_target['observer'], observer_receipt(record))
                    fault_checks['candidate_turn'] = candidate.turn
                    fault_checks['candidate_rng'] = dict(state=candidate.rng.state, draws=candidate.rng.draws)
                    fault_checks['legacy_pending_events'] = len(record.pending)
                    fault_checks['audit_pending_writes'] = len(record.audit.pending)
                    check(any(fault_checks['changed_observers']['armies'])
                          and fault_checks['legacy_pending_events']>1
                          and fault_checks['audit_pending_writes']>0, 'late fault preceded actual observer work')
                    raise ValidationRejected('injected rejection after actual candidate validation')

                def commit(number, unused_legacy_capture_rows):
                    before = prior['commands'][number-1]
                    known = expected[number-1]
                    actual = command_row(game, known['action'])
                    check(actual==known==before['actual'] and game.revision==number+1, (case_id, number, actual))
                    check(trace.last_counts==before['actual_calls'], (case_id, number, 'V3055 call counts'))
                    if number==52 and diagnostic is not None:
                        prefix = dict(arm=arm, run=historical['case']['id'], command=number)
                        output_stream = fault if case.get('fault')=='diagnostic_output' else diagnostic
                        for row in quote.rows:
                            output_stream.write(canonical(dict(prefix, **row))+'\n')
                        diagnostic.flush()
                    sink.finish()
                    legacy = sink.commands[number]
                    check(legacy==before['legacy'], (case_id, number, 'V3055 ordered receipt'))
                    return dict(command=number, position=world_position(game), actual=actual, legacy=legacy,
                                calls=trace.last_counts)

                for number in range(1,case['end']+1):
                    attempted = number
                    with ExitStack() as target:
                        if number==52:
                            target.enter_context(quote.installed(lambda: record.sequence))
                            kind = case.get('fault')
                            if kind=='validation':
                                target.enter_context(patch.object(game, 'validate', late_rejection))
                            elif kind=='legacy_output':
                                partial = target.enter_context(gzip.open(output/'legacy-partial.jsonl.gz', 'wt',
                                    encoding='utf-8', compresslevel=3))
                                fault = BrokenOutput(partial, forwarded=sink)
                                target.enter_context(patch.object(record, 'stream', fault))
                            elif kind=='diagnostic_output':
                                fault = BrokenOutput(diagnostic)
                        try:
                            row = attempt.command(game, expected[number-1]['action'], {}, begin=sink.begin, commit=commit)
                        except (ValidationRejected, OutputInterrupted) as exc:
                            check(number==52 and case.get('fault'), (case_id, number, exc))
                            already = world_position(game)
                            try:
                                attempt.command(game, 'observe_turn', {}, begin=sink.begin, commit=commit)
                            except RuntimeError as guard:
                                check('rebuild from a verified boundary' in str(guard), guard)
                            else:
                                raise AssertionError('incomplete attempt accepted reuse')
                            check(world_position(game)==already and record.invalidated, 'failure guard altered the world')
                            after_world = command_row(game, 'observe_turn')
                            after_stream = stream_position(sink)
                            check(attempt.failure['buffers_cleared'] and attempt.completed==51, attempt.failure)
                            if isinstance(exc, ValidationRejected):
                                check(case.get('fault')=='validation' and not attempt.failure['game_advanced']
                                      and after_world==before_target['world'] and after_stream['active']['events']==0
                                      and all(after_stream[key]==before_target['stream'][key]
                                              for key in after_stream if key!='active'), 'rejected command changed committed evidence')
                                check(fault_checks['candidate_rng']==expected[51]['rng']
                                      and fault_checks['candidate_turn']==expected[51]['turn'],
                                      'rejection was outside the normal candidate trajectory')
                            else:
                                check(case.get('fault') in ('legacy_output', 'diagnostic_output')
                                      and after_world==expected[51] and attempt.failure['game_advanced']
                                      and fault.writes==2 and fault.partial_bytes>0 and after_stream['active'] is not None,
                                      'partial output fault did not follow the game commit')
                                fault_checks['writes_attempted'] = fault.writes
                                fault_checks['partial_bytes'] = fault.partial_bytes
                            failure = dict(attempt.failure, message=str(exc), reused_instance_blocked=True,
                                           world=after_world, stream=after_stream, checks=fault_checks)
                            break
                        if number in (51, 52, 53):
                            receipts[str(number)] = dict(observer=observer_receipt(record), stream=stream_position(sink),
                                                        world=row['actual'], position=world_position(game))
                        if number==51:
                            before_target = receipts['51']
                            boundary = archive/f'v3055/summary/replays/{arm}-committed-51.save.json.gz'
                            check(sha(boundary)==plan['boundary_51_sha256'][arm], boundary)
                            boundary_state = open_game(plan['scenario'], boundary).to_dict()
                            check(digest(boundary_state)==row['actual']['state'], ('raw boundary world', arm))
                        results.append(row)
                        if number%15==0 or number>=51:
                            print(case_id, number, row['actual']['state'][:12], flush=True)
                check(not record.audit.errors, record.audit.errors)
                check(bool(case.get('fault'))==bool(failure), (case_id, 'requested failure did not occur'))
                if not failure:
                    check(sink.active is None and len(results)==case['end'] and not record.invalidated, case_id)
        except BaseException as exc:
            record.invalidate()
            to_json(output/'unexpected-failure.json', dict(case=case_id, attempted=attempted,
                world=world_position(game), error=repr(exc), failure=getattr(attempt, 'failure', None)))
            raise

    check(sys.monitoring.get_tool(TOOL_ID) is None and sys.monitoring.get_tool(TOOL) is None, 'leaked probe')
    result = dict(case=case_id, plan=protocol, runtime=runtime, arm=arm, native_library_sha256=native,
        historical_native_library_sha256=archived_native, inputs=inputs, commands=results, boundaries=receipts,
        quote_calls=dict(quote.counts), quote_rows=len(quote.rows), failure=failure,
        attempted_commands=attempted, world_advances=game.state.turn-1, verified_commands=len(results),
        final=world_position(game), completed=not failure,
        measurement=dict(pid=os.getpid(), arguments=sys.argv, started_utc=started,
            ended_utc=datetime.now(timezone.utc).isoformat(), cpu_seconds=process_time()-cpu,
            wall_seconds=monotonic()-wall, peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            scope='Process replay body including verified file reads, snapshots, serialization and gzip close. '
                  'Interpreter imports, this receipt write, and subsequent oracle are outside the interval.'))
    if not failure and case['recording']:
        check(bool(quote.rows), 'no selected call emitted a quote')
        result['quotes_sha256'] = sha(output/'quotes.jsonl.gz')
    if failure:
        output_name = 'legacy-partial.jsonl.gz' if case.get('fault')=='legacy_output' else 'quotes.jsonl.gz'
        if (output/output_name).exists():
            result['quarantined'] = dict(path=output_name, sha256=sha(output/output_name))
    to_json(output/('failed.json' if failure else 'sealed.json'), result)
    return int(bool(failure))


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('historical_validation', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--case', required=True)
    args = parser.parse_args()
    sys.exit(run(args.historical_validation, args.output, args.case))

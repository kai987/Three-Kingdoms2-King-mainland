"""Re-observe only the frozen N3 P/D command prefix, and stop at the first mismatch."""
from argparse import ArgumentParser
from collections import defaultdict
from contextlib import ExitStack
import fcntl
import gzip
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time_ns

from common import Catalog, HeadlessCampaign
from v3052_probe import command_row
from v3056_observation import ObservationAttempt
from v305_observe import strategy
from v306_run import runtime
from v307_run import WindowRecorder
from v3071_ai_trace import StrategicTrace
from v3071_inputs import PROTOCOL, ROOT, canonical, old_reference, originals, read, require, rows, write
from v3071_n3 import anchor_trace, window_rows


def anchor_rows(evidence):
    by_command = defaultdict(list)
    for row in evidence:
        by_command[row['commit']].append(row)
    return by_command


def save_rows(path, values):
    with path.open('w', encoding='utf-8') as handle:
        for value in values:
            handle.write(canonical(value) + '\n')


def compare_stream(actual, expected):
    def result(records):
        return dict(count=len(records), sha256=sha256(canonical(records).encode()).hexdigest())
    check = dict(actual=result(actual), original=result(expected), equivalent=actual == expected)
    if not check['equivalent']:
        for index in range(max(len(actual), len(expected))):
            left = actual[index] if index < len(actual) else None
            right = expected[index] if index < len(expected) else None
            if left != right:
                check['first_difference'] = dict(index=index, actual=left, original=right)
                break
    return check


def append(path, row):
    with path.open('a', encoding='utf-8') as handle:
        handle.write(canonical(dict(timestamp_ns=time_ns(), **row)) + '\n')
        handle.flush()


def ledger_run(original, output, arm, retry_reason, config):
    span = config['n3']['diagnostic']
    first, last = span['commands']
    frozen = read(original / 'raw/execution-freeze.json')
    engine = runtime()
    before = frozen['engine']
    for key in ('source', 'game', 'python', 'host', 'machine', 'backend', 'hash_seed', 'native_sha256'):
        require(before[key] == engine[key], ('Cannot reproduce pinned execution', key, before[key], engine[key]))
    require(engine['backend'] == span['backend'] and engine['hash_seed'] == span['hash_seed'], engine)
    receipt_root = original / f'raw/local/N3/{arm}'
    source = read(receipt_root / 'receipt.json')
    original_commands = {r['index']: r for r in source['commands']}
    legacy_rows = anchor_rows(window_rows(original, 'N3', arm))
    meal_rows = anchor_rows(window_rows(original, 'N3', arm, 'actual-meals'))
    path = output / 'advancement.jsonl'
    prior = rows(path) if path.exists() else []
    entered = [r for r in prior if r['phase'] == 'entered']
    attempt_number = 2 if retry_reason else 1
    matching_arm = [r for r in prior if r['arm'] == arm]
    if retry_reason:
        require(not any(r['phase'] == 'retried' for r in prior)
                and any(r['phase'] == 'failed' and r.get('category') == 'technical' for r in matching_arm),
                'Shared retry requires a prior technical failure in this segment')
    else:
        require(not matching_arm, ('Arm already attempted', arm))
    require(len(entered) + (last - first + 1) <= config['budgets']['hard'], 'Historical budget exhausted')
    normal = [r for r in entered if r['attempt'] == 1]
    require(retry_reason or len(normal) + (last - first + 1) <= config['budgets']['N3'], 'N3 normal cap reached')
    folder = output / arm / f'attempt-{attempt_number}'
    folder.mkdir(parents=True, exist_ok=False)
    outcome = dict(status='failed', case='N3', arm=arm, attempt=attempt_number,
                   runtime=engine, original_runtime=before, original_input_sha256=source['input_sha256'],
                   original_opening_sha256=sha256((receipt_root / 'opening.save.json.gz').read_bytes()).hexdigest(),
                   compared=[], metadata_exclusions=[], advanced_through=None)
    state_command = first
    baseline = dict(case='N3', arm=arm, attempt=attempt_number)

    def phase(name, **details):
        append(path, dict(baseline, phase=name, command=state_command, **details))

    try:
        if retry_reason:
            phase('retried', reason=retry_reason,
                  instrumentation_sha256=sha256(Path(__file__).with_name('v3071_ai_trace.py').read_bytes()).hexdigest())
        with gzip.open(receipt_root / 'opening.save.json.gz', 'rt', encoding='utf-8') as handle:
            envelope = json.load(handle)
        game = HeadlessCampaign(Catalog(ROOT / 'game/data/campaigns/208-10.json'), record_journal=False)
        game.load_save(envelope, 0)
        require(command_row(game, 'observe_turn')['state'] == read(receipt_root / 'opening-assets.json')['world'],
                ('N3 original opening loaded differently', arm))
        require(game.state.turn == first and game.state.phase == 'city', 'Unexpected opening boundary')
        with TemporaryDirectory(prefix='tk2-v3071-capture-') as temp, ExitStack() as stack:
            capture_type = old_reference('v3062_run', Path(temp)).Capture
            out = StringIO()
            recorder = WindowRecorder(out, first - 1)
            capture = capture_type()
            trace = StrategicTrace()
            trace.position = lambda: recorder.sequence
            stack.enter_context(recorder.installed())
            stack.enter_context(capture.installed())
            stack.enter_context(strategy(span['strategy']))
            stack.enter_context(trace.installed())
            attempt = ObservationAttempt(recorder, capture)
            attempt.completed = first - 1

            for index in range(first, last + 1):
                state_command = index
                current_dir = folder / str(index)
                current_dir.mkdir()
                revision = game.revision
                prior_state = game.state
                trace.command, trace.rows = index, []
                out.seek(0)
                out.truncate()

                def begin(number):
                    require(number == index, (number, index))
                    phase('entered', revision=revision, turn=game.state.turn, action='observe_turn')

                def commit(number, meal):
                    phase('committed', revision=game.revision, turn=game.state.turn)
                    issued = dict(index=number, diagnostic_rows=len(meal), **command_row(game, 'observe_turn'))
                    legacy = [json.loads(line) for line in out.getvalue().splitlines()]
                    save_rows(current_dir / 'reproduced-events.jsonl', legacy)
                    save_rows(current_dir / 'reproduced-meals.jsonl', meal)
                    check = dict(index=number, actual=issued, original=original_commands[number],
                                 ordered_events=compare_stream(legacy, legacy_rows[number]),
                                 ordered_meals=compare_stream(meal, meal_rows[number]))
                    check['equivalent'] = (check['actual'] == check['original']
                                           and check['ordered_events']['equivalent'] and check['ordered_meals']['equivalent'])
                    outcome['compared'].append(check)
                    if not check['equivalent']:
                        raise Divergence(number)

                try:
                    attempt.command(game, 'observe_turn', {}, begin=begin, commit=commit)
                except BaseException as error:
                    if game.revision == revision and game.state is prior_state:
                        phase('rolled_back', revision=revision, turn=game.state.turn)
                    elif attempt.stage != 'evidence_commit':
                        phase('committed', revision=game.revision, turn=game.state.turn)
                    phase('failed', error=repr(error), type=type(error).__name__, observation=attempt.failure,
                          category='equivalence' if isinstance(error, Divergence) else 'technical')
                    raise
                finally:
                    trace.command = None
                    save_rows(current_dir / 'diagnostic.jsonl', trace.rows)
                phase('sealed')
                outcome['advanced_through'] = index
        outcome['status'] = 'passed'
    except BaseException as error:
        outcome['error'] = repr(error)
        raise
    finally:
        write(folder / 'equivalence.json', outcome)
    return outcome


class Divergence(RuntimeError):
    """The measured arm prefix diverged from its archived production trace."""


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--arm', required=True, choices=('P', 'D'))
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--retry-technical-reason')
    args = parser.parse_args()
    config = read(PROTOCOL)
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / '.invocation-lock').open('w') as lock, originals() as original:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        anchor = anchor_trace(original, config)
        require(anchor['status'] == 'passed', anchor['status'])
        run = ledger_run(original, args.output, args.arm, args.retry_technical_reason, config)
        print(args.arm, run['status'], [row['index'] for row in run['compared']])


if __name__ == '__main__':
    main()

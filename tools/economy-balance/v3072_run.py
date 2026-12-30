"""Freeze and gather only the official V3072 historical P/D 65–68 commands."""
from argparse import ArgumentParser
from contextlib import ExitStack
import gzip
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from common import Catalog, HeadlessCampaign
from remake.errors import GameError
from v3052_probe import command_row
from v3056_observation import ObservationAttempt
from v305_observe import strategy
from v305_verify import read_save
from v306_run import runtime
from v307_run import WindowRecorder
from v3071_inputs import ROOT, git, load_module, read, require
from v3072_evidence import (Advancement, CONTRACT, Divergence, OriginalArm, compare_command, config,
    encode_rows, file_identity, frozen_member, save_mirror, shared_directory, spans, write_json)
from v3072_trace import ObservationError, Trace, registered

ENGINE_KEYS = ('source', 'game', 'python', 'host', 'machine', 'backend', 'hash_seed', 'native_sha256')
TOOLS = Path('tools/economy-balance')


class PreservedRecorder(WindowRecorder):
    """Retain thrown-away raw buffers distinctly from committed Recorder output."""
    def write(self, kind, row):
        super().write(kind, row)
        if self.pending is not None:
            sequence, event, payload = self.pending[-1]
            self.unsealed.append(dict(payload, kind=event, sequence=sequence,
                                      commit=self.audit.command_sequence))


def preserve_capture(capture_type):
    class PreservedCapture(capture_type):
        def append(self, kind, row):
            super().append(kind, row)
            self.unsealed.append(self.pending[-1])

    return PreservedCapture()


def check_engine(protocol):
    engine = runtime()
    require(all(engine[key] == protocol['engine'][key] for key in ENGINE_KEYS),
            ('Unexpected reproduction environment', engine))
    require(git('merge-base', protocol['development_base'], 'HEAD').decode().strip() ==
            protocol['development_base'], 'Wrong development ancestry')
    require(not git('status', '--porcelain'), 'Evidence producer must be a clean Git commit')
    return engine


def module_inventory():
    files = {Path(__file__).resolve()}
    for module in tuple(sys.modules.values()):
        path = getattr(module, '__file__', None)
        if path and Path(path).suffix == '.py':
            actual = Path(path).resolve()
            if actual.is_relative_to(ROOT):
                files.add(actual)
    return {str(path.relative_to(ROOT)): file_identity(path) for path in sorted(files)}


def current_inputs(protocol, inputs):
    for block in inputs.values():
        if 'members' in block:
            for relative in block['members']:
                frozen_member(block, relative)
    require(file_identity(ROOT / protocol['history']['scenario'])['sha256'] ==
            inputs['source_inputs']['members'][protocol['history']['scenario']]['sha256'], 'Historical scenario changed')


def freeze(ledger, protocol, inputs, preflight):
    engine = check_engine(protocol)
    current_inputs(protocol, inputs)
    bindings = registered(protocol)
    checked = read(preflight)
    require(checked['status'] == 'passed' and checked['executions']['runners'] <= protocol['preflight']['runners_max']
            and checked['executions']['entered'] <= protocol['preflight']['turns_max'], 'No passing bounded preflight')
    for path, identity in checked['producer_inputs'].items():
        require(file_identity(ROOT / path) == identity, ('Preflight tested different producer bytes', path))
    current = dict(engine=engine, protocol=file_identity(CONTRACT / 'protocol.json'),
        input_index=file_identity(CONTRACT / 'inputs.json'), preflight=file_identity(preflight),
        tracked_at_entry=module_inventory(),
        scope={f'{module}.{name}': spec['sha256'] for (module, name, _), spec in bindings.items()},
        external_capture=inputs['legacy_capture'], executable=sys.executable,
        version=sys.version, constitution='Clean producer commit. Subsequent executed checkout modules are recorded per command.')
    destination = ledger.root / 'producers' / engine['commit']
    destination.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(preflight, destination / 'preflight.json')
    write_json(destination / 'freeze.json', current)
    return current


def opening_game(work, protocol, original):
    file = work / 'original-opening.save.json.gz'
    file.write_bytes(original.member('opening.save.json.gz'))
    state, checksum, catalog = read_save(file)
    expected = original.opening
    require((state['seed'], state['turn'], state['phase'], checksum, catalog) ==
            (expected['seed'], expected['turn'], expected['phase'], expected['checksum'], expected['catalog']),
            ('Decoded original opening', original.arm))
    require(sorted(state['extension']) == expected['extension_keys'] and all(
        state['extension'][key] == value for key, value in expected['versions'].items()), 'Actual opening rule fields changed')
    game = HeadlessCampaign(Catalog(ROOT / protocol['history']['scenario']), record_journal=False)
    game.load_save(original.envelope, 0)
    require(game.to_dict() == state and command_row(game, 'observe_turn')['state'] == expected['world'],
            ('Official opening loader changed state', original.arm))
    file.unlink()
    return game


def run_history(ledger, protocol, inputs, arm, retry):
    engine = check_engine(protocol)
    freeze_file = ledger.root / 'producers' / engine['commit'] / 'freeze.json'
    checked = read(freeze_file)
    require(checked['engine'] == engine and checked['protocol'] == file_identity(CONTRACT / 'protocol.json') and
            checked['input_index'] == file_identity(CONTRACT / 'inputs.json'), 'Not the frozen producer invocation')
    ledger.start(arm, engine['commit'], retry)
    folder = ledger.root / 'raw' / arm / f'attempt-{ledger.attempt}'
    summary = dict(case='N3', arm=arm, invocation=ledger.invocation, producer=engine['commit'],
                   freeze=file_identity(freeze_file), status='failed', commands=[])
    attempt = trace = None
    entered = committed = False
    command = None
    try:
        folder.mkdir(parents=True, exist_ok=False)
        original = OriginalArm(inputs, protocol, arm)
        game = opening_game(folder, protocol, original)
        summary['opening'] = original.opening
        with TemporaryDirectory(prefix='tk2-v3072-legacy-') as work, ExitStack() as hooks:
            legacy = Path(work) / 'v3062_run.py'
            legacy.write_bytes(frozen_member(inputs['legacy_capture'], 'summary/sources/v3062_run.py'))
            stream = StringIO()
            recorder = PreservedRecorder(stream, 64)
            capture = preserve_capture(load_module('v3072_pinned_v3062_run', legacy).Capture)
            trace = Trace(protocol, anchor=lambda: recorder.sequence)
            hooks.enter_context(strategy(protocol['history']['strategy']))
            hooks.enter_context(recorder.installed())
            hooks.enter_context(capture.installed())
            hooks.enter_context(trace.installed())
            attempt = ObservationAttempt(recorder, capture)
            attempt.completed = 64

            for command in protocol['history']['commands']:
                ledger.command = command
                entered = committed = False
                target = folder / str(command)
                target.mkdir()
                state, revision = game.state, game.revision
                stream.seek(0)
                stream.truncate()
                recorder.unsealed, capture.unsealed = [], []
                trace.begin('N3', arm, command)

                def begin(number):
                    nonlocal entered
                    require(number == command, ('Observe next index', number, command))
                    ledger.enter(number, turn=state.turn, revision=revision)
                    entered = True

                def commit(number, meal):
                    nonlocal committed
                    ledger.append('committed', after=dict(turn=game.state.turn, revision=game.revision))
                    committed = True
                    save_mirror(target / 'events.jsonl.gz', stream.getvalue().encode())
                    save_mirror(target / 'actual-meals.jsonl.gz', encode_rows(meal))
                    issued = dict(index=number, diagnostic_rows=len(meal), **command_row(game, 'observe_turn'))
                    write_json(target / 'actual-receipt.json', dict(case='N3', arm=arm, command=number, actual=issued))
                    result = compare_command(target, original, number, issued)
                    write_json(target / 'equivalence.json', result)
                    if result['status'] != 'passed':
                        raise Divergence(number)
                    report = trace.end()
                    spans(trace.rows, report)
                    write_json(target / 'coverage.json', report)
                    save_mirror(target / 'sidecar.jsonl.gz', encode_rows(trace.rows))
                    write_json(target / 'execution-files.json', module_inventory())
                    summary['commands'].append(dict(index=number, status='passed'))
                    ledger.append('sealed', equivalence=file_identity(target / 'equivalence.json'),
                                  sidecar=file_identity(target / 'sidecar.jsonl.gz'))

                try:
                    attempt.command(game, 'observe_turn', {}, begin=begin, commit=commit)
                except BaseException:
                    if entered and state is game.state and revision == game.revision:
                        ledger.append('rolled_back', after=dict(turn=game.state.turn, revision=game.revision))
                    elif entered and not committed:
                        ledger.append('committed', after=dict(turn=game.state.turn, revision=game.revision),
                                      evidence_commit_not_reached=True)
                    recovery = ledger.root / 'unsealed' / ledger.invocation / str(command)
                    recovery.mkdir(parents=True, exist_ok=False)
                    save_mirror(recovery / 'recorder-stream-fragment.jsonl.gz', stream.getvalue().encode())
                    save_mirror(recovery / 'recorder-buffer-unsealed.jsonl.gz', encode_rows(recorder.unsealed))
                    save_mirror(recovery / 'meal-buffer-unsealed.jsonl.gz', encode_rows(capture.unsealed))
                    save_mirror(recovery / 'sidecar-unsealed.jsonl.gz', encode_rows(trace.rows))
                    write_json(recovery / 'failure.json', dict(attempt=attempt.failure, observation=trace.failure,
                                                              executed=module_inventory()))
                    raise
        require(sys.gettrace() is None and recorder.pending is None and capture.pending is None,
                'Observer lifetime did not end')
        summary['status'] = 'passed'
        ledger.append('completed', last=command, observer_uninstalled=True)
    except BaseException as error:
        category = ('equivalence' if isinstance(error, Divergence) else
                    'business' if isinstance(error, GameError) else 'technical')
        ledger.append('failed', category=category, type=type(error).__name__, error=str(error),
                      observer_uninstalled=sys.gettrace() is None, observation=trace.failure if trace else None,
                      transaction=attempt.failure if attempt else None)
        summary['failure'] = dict(category=category, message=str(error), command=command)
        raise
    finally:
        if folder.exists():
            write_json(folder / 'attempt.json', summary)
    return summary


def main():
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--freeze', type=Path, metavar='PREFLIGHT_RECEIPT')
    mode.add_argument('--arm', choices=('P', 'D'))
    parser.add_argument('--retry', type=Path, metavar='TECHNICAL_FAILURE_JSON')
    args = parser.parse_args()
    if args.retry and not args.arm:
        parser.error('--retry needs a failed arm')
    protocol, inputs = config()
    with Advancement(shared_directory(), protocol).locked() as ledger:
        if args.freeze:
            result = freeze(ledger, protocol, inputs, args.freeze)
        else:
            result = run_history(ledger, protocol, inputs, args.arm, read(args.retry) if args.retry else None)
        print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()

"""Produce at most the four official N3 commands for each authorized arm."""
from argparse import ArgumentParser
from collections import Counter
from contextlib import ExitStack
from copy import deepcopy
import gzip
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from common import Catalog, HeadlessCampaign
from remake import compact_save, domestic_transfer
from remake.campaign import digest, verified_save_content
from remake.errors import GameError
from v3052_probe import command_row
from v3056_observation import ObservationAttempt
from v305_observe import strategy
from v306_run import runtime
from v3072_evidence import Advancement, Divergence, compare_command, encode_rows, frozen_member, save_mirror, write_json
from v3072_run import PreservedRecorder, current_inputs, module_inventory, preserve_capture
from v3072_trace import registered
from v3071_inputs import load_module
from v3073_bindings import CONTRACT, ROOT, git
from v3073_protocol import config, file_identity, legacy_binding, read, read_rows, require, shared_directory
from v3073_results import COMMAND_FILES, checked_arm, comparable, original_d, read_command
from v3073_trace import EligibilityTrace

SCOPE = dict(owner='liu_zhang', source='bajun', target='wuling',
             purchase_target='jiameng', officers=['clerk-000260','clerk-000095'])


def check_engine(protocol):
    engine = runtime()
    require(engine['game'] == protocol['game'] and engine['source'] != protocol['source_base']
            and all(engine[key] == value for key,value in protocol['environment'].items()),
            ('Wrong frozen production or environment', engine))
    require(git('merge-base', protocol['development_base'], 'HEAD').decode().strip() == protocol['development_base']
            and not git('status', '--porcelain'), 'Clean producer with frozen development ancestry required')
    return engine


def preflight(root, protocol):
    def load(name):
        path = root / 'controlled-receipts' / (name+'.json')
        return read(path)

    names = {key: key for key in ('python-off4','python-on4','python-off3','python-on3',
                                  'rust-off4','rust-on4','rust-off3','rust-on3')}
    if not (root/'controlled-receipts/python-on4.json').exists():
        names['python-on4'] = 'python-on4-retry1'
    controlled = {key: load(name) for key,name in names.items()}
    for backend in ('python','rust'):
        for people in (3,4):
            off, on = (controlled[f'{backend}-{flag}{people}'] for flag in ('off','on'))
            require(off['after_dispatch'] == on['after_dispatch'] and off['convoy'] == on['convoy'],
                    ('Controlled dispatch pairing differs', backend, people))
            if 'comparable_post_dispatch' in off:
                require(off['comparable_post_dispatch'] == on['comparable_post_dispatch'],
                        ('Controlled business opening differs', backend, people))
            require(off['summary']['result']=='disabled' and
                    on['summary']['result']==('received' if people==4 else 'retained'), ('Controlled result', backend, people))
    require(controlled['python-on4']['summary'] == controlled['rust-on4']['summary'],
            'Physical arrival, reception or possession differs by backend')
    quiet, traced, rollback = (load('transaction-'+kind) for kind in ('quiet','traced','rollback'))
    require(quiet['evidence'] == traced['evidence'] and traced['summary']['actual_meals'] > 0
            and rollback['failure']['buffers_cleared'] and not rollback['failure']['game_advanced']
            and not rollback['evidence']['ledger'] and rollback['unsealed_events'],
            'No passing transparency and transactional evidence')
    rows = read_rows(root/'controlled.jsonl')
    counts = Counter(row['kind'] for row in rows)
    require(counts['runner'] <= protocol['controlled']['local_runners_max']
            and counts['entered'] <= protocol['controlled']['local_entered_max']
            and counts['rolled_back'] == 1
            and any(row['label']=='v3072-legacy-services' and row['kind']=='runner' for row in rows),
            ('Local preflight budget or missing old service check', dict(counts)))
    receipt_dir = root / 'controlled-receipts'
    return dict(status='passed', controlled=names, counts=dict(counts),
                receipts={path.name:file_identity(path) for path in sorted(receipt_dir.glob('*.json'))},
                controlled_log=file_identity(root/'controlled.jsonl'))


def freeze(ledger, protocol, inputs, binding):
    engine = check_engine(protocol)
    current_inputs(protocol, inputs)
    original_d(inputs)
    registered(legacy_binding()[0])
    registered({'observers':binding['global_observers']})
    pre = preflight(ledger.root, protocol)
    files = [CONTRACT / name for name in ('contract.md','protocol.json','bindings.json','inputs.json')]
    current = dict(engine=engine, checked_documents={path.name:file_identity(path) for path in files},
                   preflight=pre, executed_file_inventory=module_inventory(),
                   previous_producer=protocol['previous_producer'], executable=sys.executable,
                   python_build=sys.version, external_capture=inputs['legacy_capture'])
    destination = ledger.root / 'producers' / engine['commit']
    destination.mkdir(parents=True, exist_ok=False)
    write_json(destination/'freeze.json', current)
    (destination/'production.diff').write_bytes(git('diff',protocol['development_base'],'HEAD','--','source'))
    return current


def open_arm(folder, protocol, original, arm):
    value = verified_save_content(original.envelope)
    opening = deepcopy(value['state'])
    reference = original.opening
    require((opening['seed'],opening['turn'],opening['phase'],original.envelope['checksum'],
             value['catalog_sha256'],digest(opening)) == (
                reference['seed'],reference['turn'],reference['phase'],reference['checksum'],
                reference['catalog'],reference['world']), 'Wrong decoded historical opening')
    extension = opening['extension']
    require(sorted(extension) == reference['extension_keys'] and
            all(extension[key] == flag for key,flag in reference['versions'].items()) and
            domestic_transfer.FIELD not in extension, 'Wrong source opening rules')
    original_file = folder / 'original.save.json.gz'
    original_file.write_bytes(original.member('opening.save.json.gz'))
    envelope = original.envelope
    patch = {}
    if arm == 'T':
        value['state']['extension'][domestic_transfer.FIELD] = domestic_transfer.VERSION
        content = compact_save.pack(value) if envelope['version'] == 3 else value
        envelope = dict(content, checksum=digest(content))
        unpacked = verified_save_content(envelope)['state']
        patch = {f'extension.{domestic_transfer.FIELD}':dict(before='absent', after=domestic_transfer.VERSION)}
        if not unpacked['extension'].pop(domestic_transfer.FIELD, None) == domestic_transfer.VERSION or unpacked != opening:
            raise ValueError('Candidate derivation changed more than its declared field')
    load_file = folder / 'loaded.save.json.gz'
    if arm == 'D0':
        load_file.write_bytes(original_file.read_bytes())
    else:
        save_mirror(load_file, json.dumps(envelope, ensure_ascii=False, separators=(',', ':')).encode())
    game = HeadlessCampaign(Catalog(ROOT/protocol['history']['scenario']), record_journal=False)
    loaded = json.loads(gzip.decompress(load_file.read_bytes()))
    expected = verified_save_content(loaded)['state']
    game.load_save(loaded, 0)
    require(game.to_dict() == expected and game.revision == 1
            and comparable(expected) == digest(opening), 'Official load altered the frozen opening')
    report = dict(case='N3', arm=arm, turn=game.state.turn, revision=game.revision, seed=game.state.seed,
                  world=digest(expected), comparable_state=comparable(expected), rule_diff=patch,
                  original_checksum=original.envelope['checksum'], loaded_checksum=envelope['checksum'],
                  expanded_rule_values={**reference['versions'], **({domestic_transfer.FIELD:3073} if patch else {})},
                  absent_capacity_and_coordination=not any(field in expected['extension'] for field in
                      ('transport_capacity_rules_version','transport_coordination_rules_version')),
                  container=dict(from_version=original.envelope['version'],to_version=envelope['version']),
                  files={path.name:file_identity(path) for path in (original_file,load_file)})
    write_json(folder/'opening.json', report)
    return game


def observe_window(ledger, protocol, inputs, binding, original, arm, *, retry):
    engine = check_engine(protocol)
    frozen = ledger.root/'producers'/engine['commit']/'freeze.json'
    freeze_report = read(frozen)
    require(freeze_report['engine']==engine and
            all(file_identity(CONTRACT/p)==h for p,h in freeze_report['checked_documents'].items()),
            'The current invocation does not match its freeze')
    commands = protocol['history']['commands']
    if arm=='T':
        off = checked_arm(ledger.root, original, 'D0', commands, ledger.all())
        require(off['producer']==engine['commit'], 'Trial requires the same passing D0 producer')
    ledger.start(arm,engine['commit'],retry)
    folder = ledger.root/'raw'/arm/f'attempt-{ledger.attempt}'
    folder.mkdir(parents=True,exist_ok=False)
    summary = dict(case='N3',arm=arm,producer=engine['commit'],invocation=ledger.invocation,
                   freeze=file_identity(frozen),status='failed',commands=[])
    trace = attempt = None
    command = None
    try:
        game = open_arm(folder,protocol,original,arm)
        with TemporaryDirectory(prefix='tk2-v3073-capture-') as temporary, ExitStack() as stack:
            pinned = Path(temporary)/'legacy_capture.py'
            pinned.write_bytes(frozen_member(inputs['legacy_capture'],'summary/sources/v3062_run.py'))
            capture = preserve_capture(load_module('v3073_pinned_capture',pinned).Capture)
            stream = StringIO()
            recorder = PreservedRecorder(stream,64)
            trace = EligibilityTrace(binding,scope=SCOPE,anchor=lambda:recorder.sequence)
            stack.enter_context(strategy(protocol['history']['strategy']))
            stack.enter_context(recorder.installed())
            stack.enter_context(capture.installed())
            stack.enter_context(trace.installed())
            attempt = ObservationAttempt(recorder,capture)
            attempt.completed=64
            for command in commands:
                ledger.command=command
                entered=committed=False
                saved_state, revision=game.state,game.revision
                target=folder/str(command)
                target.mkdir()
                stream.seek(0)
                stream.truncate()
                recorder.unsealed,capture.unsealed=[],[]
                trace.begin('N3',arm,command)
                def begin(number):
                    nonlocal entered
                    require(number==command and saved_state.turn==number,('Wrong next turn',number,command))
                    ledger.enter(number,turn=saved_state.turn,revision=revision)
                    entered=True
                def commit(number,meals):
                    nonlocal committed
                    ledger.append('committed',after=dict(turn=game.state.turn,revision=game.revision))
                    committed=True
                    save_mirror(target/'events.jsonl.gz',stream.getvalue().encode())
                    save_mirror(target/'actual-meals.jsonl.gz',encode_rows(meals))
                    sealed_save=game.export_save(compact=True)
                    save_mirror(target/'state.save.json.gz',json.dumps(sealed_save,ensure_ascii=False,separators=(',',':')).encode())
                    receipt=dict(index=number, diagnostic_rows=len(meals), **command_row(game,'observe_turn'))
                    write_json(target/'actual-receipt.json',dict(case='N3',arm=arm,command=number,producer=engine['commit'],
                               actual=receipt, comparable_state=comparable(game.to_dict()),save_checksum=sealed_save['checksum'],
                               before_revision=revision,after_revision=game.revision))
                    if arm=='D0':
                        equality=compare_command(target,original,number,receipt)
                        write_json(target/'equivalence.json',equality)
                        if equality['status']!='passed':
                            raise Divergence(number)
                    coverage=trace.end()
                    write_json(target/'coverage.json',coverage)
                    save_mirror(target/'sidecar.jsonl.gz',encode_rows(trace.rows))
                    write_json(target/'eligibility.json',trace.calls)
                    write_json(target/'execution-files.json',module_inventory())
                    files={name:file_identity(target/name) for name in COMMAND_FILES}
                    write_json(target/'seal.json',dict(case='N3',arm=arm,command=number,producer=engine['commit'],files=files))
                    result=read_command(target,arm,number,engine['commit'])
                    require(arm=='T' or not result['candidates'],'Disabled rule entered the branch')
                    summary['commands'].append(dict(index=number,state=receipt['state'],rng=receipt['rng'],
                                                    entries=len(result['candidates']),coverage='passed'))
                    ledger.append('sealed',seal=file_identity(target/'seal.json'))
                try:
                    attempt.command(game,protocol['history']['action'],{},begin=begin,commit=commit)
                except BaseException:
                    if entered and saved_state is game.state and revision==game.revision:
                        ledger.append('rolled_back',after=dict(turn=game.state.turn,revision=game.revision))
                    elif entered and not committed:
                        ledger.append('committed',after=dict(turn=game.state.turn,revision=game.revision),
                                      evidence_commit_not_reached=True)
                    unsealed=ledger.root/'unsealed'/ledger.invocation/str(command)
                    unsealed.mkdir(parents=True,exist_ok=False)
                    save_mirror(unsealed/'events-fragment.jsonl.gz',stream.getvalue().encode())
                    save_mirror(unsealed/'recorder-buffer.jsonl.gz',encode_rows(recorder.unsealed))
                    save_mirror(unsealed/'meal-buffer.jsonl.gz',encode_rows(capture.unsealed))
                    save_mirror(unsealed/'sidecar-fragment.jsonl.gz',encode_rows(trace.rows))
                    write_json(unsealed/'eligibility-fragment.json',trace.calls)
                    write_json(unsealed/'failure.json',dict(transaction=attempt.failure,observation=trace.failure,
                               producer=engine['commit'],executed=module_inventory()))
                    raise
        require(sys.gettrace() is None and recorder.pending is None and capture.pending is None,
                'Leaked evidence hooks')
        ledger.append('completed',last=command,observer_uninstalled=True)
        summary['status']='completed'
    except BaseException as error:
        category = ('equivalence' if isinstance(error,Divergence) else
                    'business' if isinstance(error,GameError) else 'technical')
        ledger.append('failed',category=category,type=type(error).__name__,error=str(error),
                      observer_uninstalled=sys.gettrace() is None,observation=trace.failure if trace else None,
                      transaction=attempt.failure if attempt else None)
        summary['failure']=dict(category=category,type=type(error).__name__,message=str(error),command=command)
        raise
    finally:
        write_json(folder/'attempt.json',summary)
    return summary


def main():
    parser=ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--freeze',action='store_true')
    mode.add_argument('--arm',choices=('D0','T'))
    parser.add_argument('--retry',type=Path)
    args=parser.parse_args()
    if args.retry and not args.arm:
        parser.error('--retry requires the failed arm')
    protocol,inputs,binding=config()
    with Advancement(shared_directory(),protocol).locked() as ledger:
        if args.freeze:
            result=freeze(ledger,protocol,inputs,binding)
            print(json.dumps(dict(engine=result['engine'],preflight=result['preflight']['counts'])))
        else:
            result=observe_window(ledger,protocol,inputs,binding,original_d(inputs),args.arm,
                                  retry=read(args.retry) if args.retry else None)
            print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    main()

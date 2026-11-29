"""Replay a signed historical arm with (or without) the separate decision log."""
from argparse import ArgumentParser
from collections import Counter
from contextlib import ExitStack, contextmanager
import gzip
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import platform
from time import monotonic, process_time
import zipfile

from common import ROOT, TOOL_ROOT, HeadlessCampaign, to_json
from remake.campaign import digest
from remake.march_core import backend_status
from v305_observe import Recorder, identity, save, strategy
from v305_verify import check, read_json, sha
from v3052_probe import command_row, frozen, open_game
from v3055_capture import Capture


PLAN = TOOL_ROOT / 'docs/transport-safety-v3055/diagnostic-plan.json'
REPLAY_INPUTS = ('opening.save.json.gz', 'terminal.save.json.gz', 'command-hashes.json',
                 'identity.json', 'execution.json', 'events.jsonl.gz')


@contextmanager
def open_pack(root, pack, target, members):
    """Verify the signed container and exact members, then copy only named files."""
    path, manifest_path = root/pack['path'], root/pack['manifest']
    manifest = read_json(manifest_path)
    check(sha(manifest_path)==pack['manifest_sha256'], manifest_path)
    check(sha(path)==pack['sha256']==manifest['sha256'] and path.stat().st_size==manifest['bytes'], path)
    metadata = {}
    with zipfile.ZipFile(path) as archive:
        names=archive.namelist()
        check(len(names)==len(set(names)) and set(names)==set(manifest['members']),path)
        for name in names:
            rel=PurePosixPath(name)
            check(not rel.is_absolute() and '..' not in rel.parts and '\\' not in name,(path,name))
        for name in members:
            key=f'matrix/{target.name}/{name}'
            data=archive.read(key)
            expected=manifest['members'][key]
            check(len(data)==expected['bytes'] and sha256(data).hexdigest()==expected['sha256'],key)
            (target/name).write_bytes(data)
            metadata[name]=expected
    yield metadata


class OriginalStream:
    """Compare the legacy sequence as written, keeping its entire transaction order."""

    def __init__(self, stream):
        self.original = stream
        self.commands = {}
        self.active = None
        self.events = 0
        self.stream_hash = sha256()
        self.archive_hash = sha256()
        self.encoding_only_differences = 0

    def begin(self, command):
        if self.active is not None:
            raise ValueError('The preceding command has no event receipt')
        self.active = [command, sha256(), 0, Counter()]

    def write(self, line):
        seen = self.original.readline()
        actual = json.loads(line)
        if seen!=line:
            expected = json.loads(seen) if seen else {}
            if expected!=actual:
                def position(row):
                    return {k:row.get(k) for k in ('commit','sequence','kind')}
                raise ValueError(f'Historical original event differs at {self.events+1}: '
                                 f'{position(expected)} vs {position(actual)}; expected={expected}; actual={actual}')
            # Only serialization order of mapping keys may differ. Every value, list
            # order, position, commit and duplicate count has already been compared.
            self.encoding_only_differences += 1
        data = (json.dumps(actual,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\\n').encode()
        self.active[1].update(data)
        self.active[2] += 1
        self.active[3][actual['kind']] += 1
        self.archive_hash.update(seen.encode())
        self.events += 1
        self.stream_hash.update(data)

    def finish(self):
        command, content, events, kinds = self.active
        self.commands[command] = dict(sha256=content.hexdigest(), events=events, kinds=dict(kinds))
        self.active = None

    def verify_terminal(self):
        check(self.active is None and not self.original.readline(),'Replay did not consume the whole original stream')


def check_boundary(game, arm, out, number):
    """Both current public save forms load the actual committed boundary exactly."""
    saved_state = game.to_dict()
    hashes = {}
    for compact in (False, True):
        kind = 'compact' if compact else 'normal'
        payload = game.export_save(compact=compact)
        receiver=HeadlessCampaign(game.catalog,record_journal=False)
        receiver.load_save(payload,0)
        check(receiver.to_dict()==saved_state,(arm,number,kind,'reload did not preserve world/RNG'))
        hashes[kind] = digest(payload)
    if out is not None:
        save(game,out/f'boundary-{number:02d}.save.json.gz')
    return dict(command=number, world=digest(saved_state), rng=saved_state['rng'], saved=hashes)


def run(archive, output, arm, count_only):
    plan, protocol = frozen(PLAN)
    runtime = identity()
    check(backend_status()['engine']=='rust', 'Frozen historical replay requires the pinned native backend')
    check(all(runtime[k+'_tree']==v for k,v in plan['engine_tree'].items()),runtime)
    check(sha(archive/plan['protocol'])==plan['protocol_sha256'],plan['protocol'])
    for path, value in plan['game_inputs'].items():
        check(sha(ROOT/path)==value,('frozen game input',path))
    pack=plan['input_packs'][arm]
    output.mkdir(parents=True,exist_ok=False)
    raw = output/'inputs'/pack['replay_case']
    raw.mkdir(parents=True)
    started = monotonic()
    metrics, commands, boundaries = [], [], []
    with open_pack(archive,pack,raw,REPLAY_INPUTS) as inputs, strategy(plan['strategy']), ExitStack() as stack:
        historical = read_json(raw/'identity.json')
        original_host = historical['source']['host']
        receipt = read_json(raw/'execution.json')
        check(historical['source']['source']==plan['historical_execution'] and receipt['source']==historical['source'],
              (arm,'historical execution identity'))
        check(historical['case']['id']==pack['replay_case'] and historical['case']['group']==arm and
              historical['case']['strategy']==plan['strategy'] and historical['case']['seed']==plan['seed'],
              (arm,'historical input identity'))
        for field in ('source_tree','game_tree'):
            check(historical['source'][field]==runtime[field],(arm,field))
        native = ROOT/'build/march-core'/('libmarch_core.dylib' if platform.system()=='Darwin' else 'libmarch_core.so')
        original_native=receipt.get('native_library_sha256')
        if original_native:
            check(sha(native)==original_native,('native library differs',native))
        game = open_game(plan['scenario'],raw/'opening.save.json.gz')
        expected = read_json(raw/'command-hashes.json')
        check(game.state.player=='observer' and game.state.turn==1 and len(expected)==72,(arm,'opening identity'))
        extension = game.state.extension
        for k,v in historical['initial_versions'].items():
            check(extension.get(k)==v,(arm,k,extension.get(k),v))
        check(extension['route_safety_mode']==plan['arms'][arm],arm)
        with gzip.open(raw/'events.jsonl.gz','rt',encoding='utf-8') as original:
            sink=OriginalStream(original)
            record=Recorder(sink)
            trace=Capture(count_only=count_only)
            stack.enter_context(record.installed())
            stack.enter_context(trace.installed())
            diagnostic=stack.enter_context(gzip.open(output/'decision-events.jsonl.gz','wt',
                                       compresslevel=3,encoding='utf-8')) if not count_only else None
            for number, known in enumerate(expected,1):
                action = known['action']
                check(action=='observe_turn',(number,action))
                sink.begin(number)
                cpu, wall = process_time(), monotonic()
                # Mutation/legacy emission completes before a new evidence record can commit.
                rows=trace.command(lambda: record.command(game,action,{}),number=number,
                                   ledger_position=lambda: record.sequence)
                tracked_cpu, tracked_wall = process_time()-cpu, monotonic()-wall
                sink.finish()
                if diagnostic is not None:
                    for row in rows:
                        row['arm']=arm
                        diagnostic.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n')
                actual=command_row(game,action)
                check(actual==known,(arm,number,'historical state or RNG differs',known,actual))
                commands.append(dict(command=number,actual=actual,legacy=sink.commands[number],
                                     actual_calls=trace.last_counts))
                metrics.append(dict(command=number, events=len(rows), command_cpu=tracked_cpu, command_wall=tracked_wall,
                                    included_serialization_cpu=process_time()-cpu, included_serialization_wall=monotonic()-wall))
                if number in (42,51,61):
                    boundaries.append(check_boundary(game,arm,output if not count_only else None,number))
                if number % 10 == 0 or number in (43,52,62,72):
                    print(arm,'counts only' if count_only else 'decision log',number,'exact',f'{tracked_wall:.3f}s',flush=True)
            sink.verify_terminal()
            check(not record.audit.errors,record.audit.errors)
            end=game.to_dict()
            check(end==open_game(plan['scenario'],raw/'terminal.save.json.gz').to_dict(),(arm,'terminal save'))
            finish_turn=game.state.turn
            save(game,output/'terminal.save.json.gz')
            before_flush=monotonic()
    import resource
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if platform.system()=='Darwin' else 1024)
    result=dict(protocol=protocol,run=pack['replay_case'],arm=arm,decision_logging=not count_only,
         historical_host=original_host,runtime=runtime,native_library=sha(native),archived_native_library=original_native,
         original_inputs=inputs,preflight_to_completed_seconds=monotonic()-started,
         flush_seconds=monotonic()-before_flush,rss_mib= rss,
         evidence_count=trace.sequence, actual_commands=len(commands), actual_turns=finish_turn-1,parent_save=sha(raw/REPLAY_INPUTS[0]),
         historical_event_count=sink.events, historical_decompressed_sha256=sink.archive_hash.hexdigest(),
         exact_ordered_event_identity_sha256=sink.stream_hash.hexdigest(),
         mapping_key_order_differences=sink.encoding_only_differences,
         boundaries=boundaries,commands=commands,metrics=metrics)
    to_json(output/'replay.json',result)


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('historical_validation',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--arm',choices=('B1','B2'),required=True)
    p.add_argument('--count-only',action='store_true')
    a=p.parse_args()
    run(a.historical_validation,a.output,a.arm,a.count_only)

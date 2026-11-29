"""Frozen V306 commands and raw observations. No instrumentation calls a simulation rule."""
from argparse import ArgumentParser
from collections import Counter
from contextlib import ExitStack, contextmanager
import gzip
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
from time import monotonic, process_time

from common import Catalog, HeadlessCampaign, TOOL_ROOT, git, to_json
from remake import army_ration_budget, march_supply, winter_forecast
from remake.campaign import digest
from remake.march_core import backend_status
from v305_observe import Recorder, save, strategy
from v3052_probe import command_row, frozen, open_game
from v3055_capture import freeze
from v3055_replay import OriginalStream, REPLAY_INPUTS, check_boundary, open_pack
from v3056_observation import ObservationAttempt
from v305_verify import check, read_json, sha

PROTOCOL = TOOL_ROOT/'docs/army-ration-budget-v306/protocol.json'
TOOL_ID = 4
CORE = 'build/march-core/libmarch_core.dylib'
ADVANCE_CODE = march_supply.advance_unit.__code__


def canonical(row):
    return json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


class Tee:
    def __init__(self):
        self.comparison = None
        self.stream = None

    def write(self, line):
        if self.comparison and self.comparison.active:
            self.comparison.write(line)
        if self.stream:
            self.stream.write(line)


class Probe:
    def __init__(self, mode, begins_after):
        self.mode = mode
        self.begins_after = begins_after
        self.pending = None
        self.last_counts = {}
        self.failed_counts = {}
        self.calls = {
            army_ration_budget.segment.__code__: 'segment',
            winter_forecast.ration_profile.__code__: 'forecast_request',
            winter_forecast._profile.__wrapped__.__code__: 'forecast_miss',
            winter_forecast.estimate.__code__: 'legacy_forecast',
            march_supply._meal.__code__: 'daily_ration',
        }

    def install_paths(self, game):
        self.calls[game._travel_path.__func__.__code__] = 'path'

    @contextmanager
    def installed(self):
        monitor = sys.monitoring
        event = monitor.events.PY_RETURN
        monitor.use_tool_id(TOOL_ID, 'tk2-v306-ration')
        try:
            monitor.register_callback(TOOL_ID, event, self.returned)
            for code in self.calls:
                monitor.set_local_events(TOOL_ID, code, event)
            yield
        finally:
            for code in self.calls:
                monitor.set_local_events(TOOL_ID, code, 0)
            monitor.register_callback(TOOL_ID, event, None)
            monitor.free_tool_id(TOOL_ID)

    def command(self, invoke, *, number, ledger_position):
        if self.pending is not None:
            raise RuntimeError('Nested capture')
        self.number, self.position = number, ledger_position
        self.counts = Counter()
        self.pending = []
        try:
            invoke()
            self.last_counts = dict(self.counts)
            self.failed_counts = {}
            return self.pending
        except BaseException:
            self.failed_counts = dict(self.counts)
            raise
        finally:
            self.pending = self.position = None

    def returned(self, code, offset, result):
        if self.pending is None or self.number <= self.begins_after:
            return
        name = self.calls[code]
        self.counts[name] += 1
        if self.mode != 'detail':
            return
        frame = sys._getframe(1)
        d = frame.f_locals
        parent = frame.f_back
        row = None
        if name == 'daily_ration' and parent.f_code is ADVANCE_CODE:
            motion = parent.f_locals
            unit = motion['unit']
            supply = d['supply']
            used, missing = result
            row = dict(unit=unit['id'], unit_kind=motion['unit_kind'], owner=unit['owner'],
                officers=list(unit['officers']), source=motion['journey']['source'],
                target=motion['journey']['target'], route=motion['quote']['path'],
                roads=[leg['id'] for leg in motion['quote']['routes']], tick=motion['tick'],
                city=motion['city_id'], status=unit.get('status'), start_tick=supply['start_tick'],
                position_before=motion['position'], position_after=(supply['winter']['work'] if 'winter' in supply
                    else supply['route_days']*644000),
                units=d['units'], weight=d['weighted'], charge=d['charge'], divisor=d['divisor'],
                before_credit=d['prior'], after_credit=supply['credit_units'],
                bag_before=supply['remaining']+used, bag_after=supply['remaining'],
                loaded=supply['loaded'], paid=used, missing_scaled=missing, moved=motion['moved'],
                quoted_weight=motion['budget'], mandatory=motion['leg_budget'],
                refill=motion['refill'], price=freeze(motion.get('projected')),
                on_road_order=motion['road_motion'] is not None)
        elif name == 'forecast_request':
            projection, cumulative = result
            row = dict(position=d['position'], stop=d['stop'], ordinal=d['ordinal'], offset=d['start_in'],
                       as_of=d['pool']['tick'], regions=d['marks'], ice=d['ice_marks'],
                       ranks=d['pool']['options'], roads=[p['id'] for p in d['quote']['routes']],
                       days=projection.days, gross=projection.food, cumulative=cumulative,
                       bounded=projection.bounded)
        if row is not None:
            self.pending.append(dict(row, kind=name, commit=self.number, order=len(self.pending)+1,
                                     after_legacy_sequence=self.position()))


def write_line(stream, row):
    stream.write(canonical(row)+'\n')


def runtime():
    return dict(commit=git('rev-parse','HEAD').decode().strip(),
        source=git('rev-parse','HEAD:source').decode().strip(),
        game=git('rev-parse','HEAD:game').decode().strip(), python=sys.version.split()[0],
        host=platform.platform(), machine=platform.machine(), backend=backend_status()['engine'],
        hash_seed=os.environ.get('PYTHONHASHSEED'), native_sha256=sha(TOOL_ROOT/CORE))


def check_input(plan, archive, case, output, stack):
    arm = case['arm']
    if case['seed'] != 2026:
        return None, None
    pack = plan['packs'][arm]
    destination = output/pack['replay_case']
    destination.mkdir()
    verified = stack.enter_context(open_pack(archive, pack, destination, REPLAY_INPUTS))
    check(verified == plan['members'][arm], (arm,'pinned original members'))
    return destination, verified


def run(plan, protocol, archive, case, output, active):
    output.mkdir(parents=True, exist_ok=False)
    manifest = dict(status='failed', case=case, enabled=active, protocol=protocol, runtime=runtime(),
                    run_hours_limit=plan['run_hours_limit'], prefix={}, commands=[])
    attempt = None
    started = monotonic()
    limit = plan['run_hours_limit'][case['family']+'_per_arm'] * 3600
    try:
        with strategy(case['strategy']), ExitStack() as stack:
            original, inputs = check_input(plan, archive, case, output, stack)
            expected = read_json(original/'command-hashes.json') if original else None
            manifest['original_inputs'] = inputs
            start = case['start']
            if case['family']=='local':
                game = open_game(case['scenario'], original/'opening.save.json.gz')
            else:
                game = HeadlessCampaign(Catalog(TOOL_ROOT/'game/data/campaigns'/f"{case['scenario']}.json"),
                                        record_journal=False)
                flags = {army_ration_budget.FIELD: army_ration_budget.VERSION} if active else {}
                game.command('new',dict(plan['configuration'], seed=case['seed'],
                    route_safety_mode=plan['arms'][case['arm']], **flags),0)
            manifest['opening'] = command_row(game,'new')
            if original is not None:
                recorded = open_game(case['scenario'], original/'opening.save.json.gz')
                opening = game.to_dict()
                opening['extension'].pop(army_ration_budget.FIELD,None)
                check(opening==recorded.to_dict(),'Original opening differs')
            left = stack.enter_context(gzip.open(original/'events.jsonl.gz', 'rt', encoding='utf-8')) if original else None
            sink = Tee()
            if left:
                sink.comparison = comparison = OriginalStream(left)
            else:
                comparison = None
            diagnostic = stack.enter_context(gzip.open(output/'rations.jsonl.gz', 'wt', encoding='utf-8',compresslevel=3))
            events = stack.enter_context(gzip.open(output/'events.jsonl.gz', 'wt', encoding='utf-8',compresslevel=3))
            recorder = Recorder(sink)
            capture = Probe('detail', start)
            capture.install_paths(game)
            stack.enter_context(recorder.installed())
            stack.enter_context(capture.installed())
            attempt = ObservationAttempt(recorder, capture)
            should_compare = bool(comparison)
            first_rng = None
            first_world = None
            boundary = None
            if not start:
                save(game,output/'opening.save.json.gz')

            def begin(number):
                if should_compare:
                    comparison.begin(number)
                if number > start:
                    sink.stream = events

            def commit(number, rows):
                if should_compare:
                    comparison.finish()
                actual = command_row(game,'observe_turn')
                if should_compare:
                    check(actual==expected[number-1], (case['id'],number,'historical world or RNG differs'))
                for row in rows:
                    write_line(diagnostic,row)
                manifest['commands'].append(dict(index=number, **actual, diagnostic_rows=len(rows),
                    legacy=comparison.commands[number] if should_compare else None, calls=capture.last_counts))
                return actual

            for number in range(1, case['end']+1):
                check(monotonic()-started <= limit, 'Frozen per-arm running time exceeded')
                if number==start+1 and start:
                    boundary = check_boundary(game, case['id'], output, start)
                    manifest['prefix'] = dict(boundary=boundary, events=comparison.events,
                        original_bytes=comparison.archive_hash.hexdigest(),
                        exact_order=comparison.stream_hash.hexdigest(),
                        mapping_key_order_differences=comparison.encoding_only_differences)
                    if active:
                        army_ration_budget.configure(game.state, army_ration_budget.VERSION)
                should_compare = bool(comparison) and (not active or number<=start)
                actual = attempt.command(game,'observe_turn',{},begin=begin,commit=commit)
                if expected and number>start and not should_compare:
                    known = expected[number-1]
                    # Rule presence is excluded solely for comparison against the archived off world.
                    world = game.to_dict()
                    world['extension'].pop(army_ration_budget.FIELD, None)
                    first_world = first_world or (number if digest(world)!=known['state'] else None)
                    first_rng = first_rng or (number if actual['rng']!=known['rng'] else None)
                if number % 10 == 0 or number in (start, case['end']):
                    print(case['id'], active, number, flush=True)
            check(not recorder.audit.errors, recorder.audit.errors)
            if comparison and not active and case['end']==72:
                comparison.verify_terminal()
                check(game.to_dict()==open_game(case['scenario'],original/'terminal.save.json.gz').to_dict(),
                      'Historical terminal save differs')
            manifest.update(first_world=first_world,first_rng=first_rng,complete=attempt.completed,
                            original_events=comparison.events if comparison else 0, duration=monotonic()-started,
                            final=check_boundary(game,case['id'],None,case['end']),
                            surviving_factions=sorted({city.owner for city in game.state.cities.values()}-{'neutral'}))
            save(game,output/'terminal.save.json.gz')
        recorded_files = [name for name in ('events.jsonl.gz','rations.jsonl.gz','terminal.save.json.gz',
                         'opening.save.json.gz',f"boundary-{case['start']:02d}.save.json.gz") if (output/name).is_file()]
        manifest.update(status='complete', files={name:sha(output/name) for name in recorded_files})
        if original:
            for name in REPLAY_INPUTS:
                (original/name).unlink()
            original.rmdir()
    except BaseException as exc:
        manifest.update(error=repr(exc), failed_attempt=attempt.failure if attempt else None)
        raise
    finally:
        to_json(output/'execution.json',manifest)


def time_command(plan, protocol, checkpoint, output, active):
    output.mkdir(parents=True,exist_ok=False)
    rows=[]
    with strategy(211):
        for number in range(plan['timings']['warmup'] + plan['timings']['samples']):
            game = open_game('208-10',checkpoint)
            if active:
                army_ration_budget.configure(game.state,army_ration_budget.VERSION)
            probe = Probe('counts',0)
            probe.install_paths(game)
            cpu, wall = process_time(), monotonic()
            with probe.installed():
                probe.command(lambda: game.command('observe_turn',{},game.revision),number=1,ledger_position=lambda:0)
            receipt=command_row(game,'observe_turn')
            encoded=canonical(game.export_save(compact=True))
            rows.append(dict(index=number,warmup=number<plan['timings']['warmup'],cpu=process_time()-cpu,
                wall=monotonic()-wall, receipt=receipt, save_bytes=len(encoded.encode()), counts=probe.last_counts,
                rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1048576 if sys.platform=='darwin' else 1024)))
    to_json(output/'timing.json',dict(protocol=protocol,runtime=runtime(),enabled=active,
            same_checkpoint=sha(checkpoint),rows=rows))


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('case')
    parser.add_argument('mode',choices=('off','on'))
    parser.add_argument('--checkpoint',type=Path)
    args=parser.parse_args()
    plan, protocol=frozen(PROTOCOL)
    env=runtime()
    check(env['machine']=='arm64' and env['backend']=='rust' and env['hash_seed']=='0'
          and env['python'].startswith('3.13.') and env['native_sha256']==plan['native_sha256'],env)
    for path,value in plan['inputs'].items():
        check(sha(TOOL_ROOT/path)==value,('catalog or map changed',path))
    for path,value in plan['candidate_files'].items():
        check(sha(TOOL_ROOT/path)==value,('candidate identity drift',path))
    try:
        check(subprocess.run(['git','diff','--quiet','HEAD','--','source','game'],
                  cwd=TOOL_ROOT,check=False).returncode==0,'Execute committed code only')
        if args.checkpoint:
            time_command(plan,protocol,args.checkpoint,args.output,args.mode=='on')
        else:
            run(plan,protocol,args.archive,plan['cases'][args.case],args.output,args.mode=='on')
    finally:
        sys.stdout.flush()


if __name__ == '__main__':
    main()

"""Capture road safety experiments through ordinary campaign commands."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import ExitStack, contextmanager
from copy import deepcopy
import gzip
import json
from pathlib import Path
import platform
import resource
import subprocess
import sys
from time import monotonic, process_time
from unittest.mock import patch

from common import ROOT, TOOL_ROOT, Catalog, HeadlessCampaign, git, to_json
from remake import command_books, logistics, logistics_strategy, march_supply, winter_travel, winter_weather
from remake import transport_capacity, winter_climate
from remake.campaign import digest
from remake.march_core import backend_status
from v212_experiments import configured
from v23_climate import FEATURES
from v231_observe import CampaignObservation
from v302_audit import Audit
from v305_verify import sha, normalized, verify_run

PROTOCOL = TOOL_ROOT/'docs/transport-safety-v305/protocol.json'


def protocol():
    return json.loads(PROTOCOL.read_bytes())


def identity():
    frozen=protocol()
    for name, value in frozen['game_input_sha256'].items():
        if sha(ROOT/name)!=value:
            raise ValueError(f'Frozen game input changed: {name}')
    paths=sorted(Path(__file__).parent.glob('v305*.py'))+[PROTOCOL]
    next_protocol=TOOL_ROOT/'docs/transport-safety-v3051/protocol.json'
    if next_protocol.exists():
        paths.append(next_protocol)
    return dict(source=git('rev-parse','HEAD').decode().strip(),
                source_tree=git('rev-parse','HEAD:source').decode().strip(),
                game_tree=git('rev-parse','HEAD:game').decode().strip(),
                files={str(path.relative_to(TOOL_ROOT)):sha(path) for path in paths},
                host=dict(platform=platform.platform(),python=sys.version.split()[0],
                          machine=platform.machine(),cpu=cpu_name(),backend=backend_status()['engine']))


def cpu_name():
    if sys.platform=='darwin':
        return subprocess.check_output(['sysctl','-n','machdep.cpu.brand_string'],text=True).strip()
    return platform.processor() or platform.machine()


def save(game,path):
    with gzip.open(path,'wt',compresslevel=3,encoding='utf-8') as stream:
        json.dump(game.export_save(compact=True),stream,ensure_ascii=False,separators=(',',':'))


def read(path):
    with gzip.open(path,'rt',encoding='utf-8') as stream:
        data=json.load(stream)
    return data.get('save',data)


def _unit(kind,row):
    journey=row['journeys'][-1] if kind=='convoy' else row
    supply=journey['supply']
    return dict(unit_kind=kind,unit_id=row['id'],owner=row['owner'],officers=list(row['officers']),
        state=row['status'],city=march_supply.current_city(journey),source=journey['quote']['path'][0],
        target=journey['quote']['path'][-1],roads=[r['id'] for r in journey['quote']['routes']],
        work=winter_travel.work(supply),clock=supply['clock_tick'],bag=supply['remaining'],
        cargo=dict(row['cargo']) if kind=='convoy' else None,required_missing_days=supply['shortage_days'],
        losses=supply['lost'],consumed=supply['consumed'])


class Recorder(CampaignObservation):
    """Keep an ordered command buffer so a rejected candidate posts no transactions."""

    def __init__(self,stream,focus=None):
        super().__init__(stream,flows=False,full_ledger=True)
        self.focus=focus
        self.sequence=0
        self.pending=None
        self.invalidated=False
        self.audit=Audit(self,channels=True,ordered=True,stamp=self.stamp)

    def require_usable(self):
        if self.invalidated:
            raise RuntimeError('Observation attempt is incomplete; rebuild from a verified boundary')

    def invalidate(self):
        self.invalidated=True

    def stamp(self):
        self.sequence+=1
        return self.sequence

    def write(self,kind,row):
        if self.pending is not None:
            order=row.get('_sequence')
            if order is None:
                order=self.stamp()
            payload={key:value for key,value in row.items() if key not in ('kind','_sequence')}
            self.pending.append((order,kind,deepcopy(payload)))
        else:
            super().write(kind,row)

    def completed_command(self,game,action,old,audit):
        super().completed_command(game,action,old,audit)
        state=game.state
        self.write('command_assets',dict(turn=state.turn,
            units=[_unit(kind,row) for kind,rows in (('convoy', logistics._pool(state)['convoys']),
                ('march', state.extension['travel']['marches'])) for row in rows],
            cooldown=dict(logistics._pool(state)['receipts'])))

    @contextmanager
    def installed(self):
        self.require_usable()

        def stock_events(kind,row):
            if kind in ('city_meal_settled','unit_meal_settled','relief_handoff','relief_cancelled',
                        'relief_replanned','forecast_requote') or kind.startswith('road_'):
                self.write(kind,row)

        spend=command_books.spend
        change=logistics._cargo_change
        emit=HeadlessCampaign._emit_event
        ai_report=HeadlessCampaign._report_ai

        def book(state,city,kind):
            before=command_books.remaining(state,city.owner)
            paid=spend(state,city,kind)
            if paid:
                orders=state.extension['command_books']['factions'][city.owner]['orders']
                self.write('book_spend',dict(turn=state.turn,city=city.id,owner=city.owner,action=kind,
                    ordinal=len(orders),amount=paid,before=before,after=command_books.remaining(state,city.owner)))
            return paid

        def cargo(row,kind,values,day,reference=None):
            first=len(row['cargo_ledger'])
            result=change(row,kind,values,day,reference)
            for entry in row['cargo_ledger'][first:]:
                self.write('cargo_posting',dict(convoy=row['id'],owner=row['owner'],operation=entry['kind'],
                    tick=entry['day'],before=entry['before'],after=entry['after'],reference=entry['reference']))
            return result

        def game_event(game,state,kind,**values):
            result=emit(game,state,kind,**values)
            if kind=='battle_result':
                self.write('battle_settled',dict(turn=state.turn,record=result))
            return result

        def strategic(game,state,city,action,target=None):
            result=ai_report(game,state,city,action,target)
            if action=='attack':
                self.write('ai_sortie',dict(turn=state.turn,owner=city.owner,source=city.id,target=target))
            return result

        with ExitStack() as stack:
            self.attach(stack)
            real_advance=march_supply.advance_unit

            def advance(game,state,row,journey,*args,**kwargs):
                result=real_advance(game,state,row,journey,*args,**kwargs)
                kind=kwargs.get('unit_kind','march')
                if self.focus==(kind,row['id'],row['owner']):
                    self.write('focused_position', _unit(kind,row))
                return result

            stack.enter_context(patch.object(march_supply,'advance_unit',advance))
            stack.enter_context(patch.object(command_books,'spend',book))
            stack.enter_context(patch.object(logistics,'_cargo_change',cargo))
            stack.enter_context(patch.object(HeadlessCampaign,'_emit_event',game_event))
            stack.enter_context(patch.object(HeadlessCampaign,'_report_ai',strategic))
            stack.enter_context(self.audit.install())
            stack.enter_context(logistics_strategy.observing(stock_events))
            stack.enter_context(transport_capacity.observing(lambda kind,row:self.write('convoy_'+kind,row)))
            stack.enter_context(winter_weather.experiment(0,observe=self.weather,detailed=True))
            yield

    def observe_transport(self,state,kind,row,values):
        super().observe_transport(state,kind,row,values)
        if kind in ('transport_departed','transport_arrived','transport_returned','transport_weather'):
            self.write('convoy_event',dict(_unit('convoy',row),event=kind,reason=values.get('reason','outbound'),
                receipt_tick=values.get('receipt_tick'), amounts=values.get('amounts'),
                valid_owner=state.cities[row['target']].owner))

    def command(self,game,action,payload):
        self.require_usable()
        previous=game.state
        revision=game.revision
        start=self.sequence
        self.pending=[]
        try:
            with self.audit.command(game,action):
                self.write('issued_command',dict(action=action,payload=payload,revision=game.revision))
                result=game.command(action,payload,game.revision)
            self.after_command(game,previous,None)
            self.completed_command(game,action,previous,self.audit)
            rows,self.pending=self.pending,None
            for seq,kind,row in sorted(rows):
                super().write(kind,dict(row,sequence=seq,commit=self.audit.command_sequence))
        except BaseException:
            self.invalidate()
            if game.state is previous and game.revision==revision:
                self.sequence=start
            raise
        finally:
            self.pending=None
        return result


def settings(case):
    frozen=protocol()
    mode=frozen['arms'][case['group']]
    return {} if mode=='off' else dict(route_safety_rules_version=case.get('road_rules',305),route_safety_mode=mode)


@contextmanager
def strategy(version):
    if version==212:
        with configured('G4al'):
            yield
    elif version==211:
        with logistics_strategy.experiment(4,army=True,recovery=True):
            yield
    else:
        raise ValueError(f'Unsupported frozen AI strategy: {version}')


def prepare(case):
    mode=settings(case)
    if case.get('fixture'):
        sys.path.insert(0,str(TOOL_ROOT/'tests'))
        from test_remake_transport_safety import start
        game,target=start(case['fixture'],'observer' if case['fixture']=='march' else 'wu',
                          weather=23,mode=protocol()['arms'][case['group']],engine=HeadlessCampaign)
        return game,(case['fixture'],target,'wu')
    game=HeadlessCampaign(Catalog(ROOT/'game/data/campaigns'/f"{case['scenario']}.json"),record_journal=False)
    if case.get('input'):
        if sha(Path(case['input']))!=case['input_sha256']:
            raise ValueError('Original checkpoint hash mismatch')
        game.load_save(read(Path(case['input'])),0)
        if game.state.turn!=case['start']:
            raise ValueError('Original checkpoint turn differs from frozen window')
        if mode:
            from remake import route_safety
            route_safety.configure(game.state,mode[route_safety.FIELD],mode[route_safety.MODE])
        focus=tuple(case['focus']) if 'focus' in case else None
        return game,focus
    frozen=protocol()
    options=dict(frozen['matrix']['base_options'],**mode)
    options['weather_options']=winter_climate.flags(*FEATURES['W4'])
    options['strategic_granary_options']=dict(proactive=True,winter=True,relay=False)
    game.command('new',dict(faction='observer',difficulty='normal',seed=case['seed'],**options),0)
    for key,value in options.items():
        if key.endswith('_version') and game.state.extension.get(key)!=value:
            raise ValueError(f'Rules initialized differently from the frozen plan: {key}')
    if any(game.state.extension.get(key) for key in frozen['matrix']['disabled']):
        raise ValueError('A separate experiment was enabled')
    return game,None


def step(game,issue):
    if game.state.player=='observer':
        return issue('observe_turn',{})
    until=game.state.turn+1
    while game.state.turn<until or game.state.phase=='arrivals':
        phase=game.state.phase
        if phase=='city':
            issue('end_turn',{})
        elif phase=='ai':
            issue('ai',dict(turn=game.state.turn))
        elif phase=='arrivals':
            issue('arrivals',{})
        else:
            raise ValueError(f'Controlled fixture reached an unexpected phase: {phase}')


def execute_case(task):
    root,case,source,measured=task
    output=root/case['id']
    completion=output/'identity.json'
    if completion.exists():
        prior=json.loads(completion.read_bytes())
        if (prior['case'],prior['source'],prior['measured'])!=(case,source,measured):
            raise ValueError(f'Existing evidence has a different identity: {output}')
        return prior
    output.mkdir(parents=True,exist_ok=False)
    started=monotonic()
    timelines=[]
    with strategy(case['strategy']), ExitStack() as stack:
        game,focus=prepare(case)
        opened=game.to_dict()
        start=game.state.turn
        save(game,output/'opening.save.json.gz')
        record=None
        if measured:
            stream=stack.enter_context(gzip.open(output/'events.jsonl.gz','wt',compresslevel=3,encoding='utf-8'))
            record=Recorder(stream,focus)
            stack.enter_context(record.installed())

        def issue(action,payload):
            if record is not None:
                record.command(game,action,payload)
            else:
                game.command(action,payload,game.revision)
            document=game.to_dict()
            timelines.append(dict(action=action,turn=game.state.turn,state=digest(document),rng=document['rng']))

        if case.get('fixture')=='convoy' and case['group']=='B2':
            from remake import route_safety
            offer=route_safety.view(game,game.state,'wu')['options'][0]
            issue(route_safety.ORDER,route_safety._inputs(offer))
        times=[]
        while game.state.turn<start+case['turns'] and game.state.phase!='finished':
            if case.get('fixture') and game.state.extension['route_safety']['history']:
                break
            cpu,wall=process_time(),monotonic()
            step(game,issue)
            times.append(dict(turn=game.state.turn,cpu=process_time()-cpu,wall=monotonic()-wall))
            if case.get('raw_window_stop')==game.state.turn:
                save(game,output/'original-window-end.save.json.gz')
        terminal=game.to_dict()
        save(game,output/'terminal.save.json.gz')
        to_json(output/'command-hashes.json',timelines)
        if record is not None:
            record.armies.write(output,game.state)
            if record.audit.errors:
                raise ValueError(f'City postings did not reconcile: {record.audit.errors}')
        flushed=monotonic()
    row=dict(case=case,source=source,measured=measured,completed_turns=terminal['turn']-start,
             outcome='controlled_complete' if case.get('fixture') and terminal['extension']['route_safety']['history'] else
                     'complete' if terminal['turn']==start+case['turns'] else 'natural_end',
             opening=normalized(opened),closing=normalized(terminal),rng=terminal['rng'],
             initial_versions={key:value for key,value in opened['extension'].items()
                               if key.endswith('_version') or key in ('route_safety_mode','transport_capacity_options')},
             cpu_turns=times,wall_including_evidence=monotonic()-started,flush_wall=monotonic()-flushed,
             peak_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if sys.platform=='darwin' else 1024),
             sha256={str(path.relative_to(output)):sha(path) for path in sorted(output.iterdir()) if path.is_file()})
    to_json(completion,row)
    print(case['id'],row['completed_turns'],row['outcome'],flush=True)
    return row


def cases(phase,archive):
    frozen=protocol()
    rows=[]
    for group in frozen['arms']:
        if phase in ('matrix','preflight'):
            for scenario,seed,ai in frozen['cases']:
                if phase=='preflight' and (scenario,ai)!=('208-10',211):
                    continue
                rows.append(dict(id=f'{group}-{scenario}-{seed}-{ai}',group=group,scenario=scenario,seed=seed,
                                 strategy=ai,turns=3 if phase=='preflight' else frozen['turns_per_case']))
        elif phase=='fixed':
            if archive is None:
                raise ValueError('Pass the original archive directory for fixed checkpoints')
            for file,checksum in frozen['fixed_reference_sha256'].items():
                if sha(archive/file)!=checksum:
                    raise ValueError(f'Original fixed reference changed: {file}')
            for ident,sample in frozen['fixed_inputs'].items():
                rows.append(dict(id=f'{group}-{ident}',group=group,scenario=sample['scenario'],seed=sample['seed'],
                    strategy=sample['strategy'],turns=sample['stop']-sample['turn'],start=sample['turn'],
                    input=str(archive/sample['file']),input_sha256=sample['sha256'],fixture_id=ident))
        elif phase=='history':
            if archive is None:
                raise ValueError('Pass the original archive directory for fixed checkpoints')
            for ident,sample in frozen['history'].items():
                if not isinstance(sample,dict):
                    continue
                path=archive/sample['file']
                raw=read(path)
                ext=raw['state']['extension']
                ai=ext.get('ai_logistics_strategy_version')
                rows.append(dict(id=f'{group}-{ident}',group=group,scenario=sample['scenario'],
                    strategy=ai,seed=raw['state']['seed'],start=sample['turn'],input=str(path),
                    input_sha256=sample['sha256'],raw_window_stop=sample['stop'],
                    turns=sample.get('extended_stop',sample['stop'])-sample['turn'],
                    focus=[sample['kind'],sample['id'],sample['owner']]))
        else:
            if group=='B2':
                for kind in ('convoy','march'):
                    rows.append(dict(id=f'controlled-{kind}',group=group,scenario='208-10',strategy=211,seed=2026,
                                     turns=4,fixture=kind,focus=[kind,1,'wu']))
    return rows


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=('controlled','history','fixed','preflight','matrix'))
    parser.add_argument('output',type=Path)
    parser.add_argument('--archive',type=Path)
    parser.add_argument('--workers',type=int,default=3)
    parser.add_argument('--unobserved',action='store_true')
    parser.add_argument('--only',choices=('B0','B1','B2'))
    parser.add_argument('--gate',type=Path)
    args=parser.parse_args()
    source=identity()
    selected=cases(args.phase,args.archive)
    if args.only:
        selected=[case for case in selected if case['group']==args.only]
    if not 1<=args.workers<=protocol()['matrix']['workers_max']:
        parser.error('Workers exceed the frozen protocol')
    if args.phase=='matrix':
        gate=json.loads(args.gate.read_bytes()) if args.gate else {}
        if (gate.get('source')!=source or any(gate.get(key)!='pass' for key in ('G1','G2','ledger_preflight'))
                or args.unobserved or args.only or git('status','--porcelain','--','game','source','crates','tools/economy-balance')):
            parser.error('Matrix requires complete G1, G2 and ledger preflight on the same committed source')
    to_json(args.output/'plan.json',dict(source=source,cases=selected,phase=args.phase))
    completed=[]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        active={pool.submit(execute_case,(args.output,c,source,not args.unobserved)):c for c in selected}
        for job in as_completed(active):
            try:
                record=job.result()
                if record['measured']:
                    verify_run(args.output,record)
                completed.append(record)
            except Exception as error:
                for other in active:
                    other.cancel()
                to_json(args.output/'capture-error.json',dict(case=active[job],error=str(error)))
                raise
    to_json(args.output/'completed.json',sorted(completed,key=lambda row:row['case']['id']))


if __name__=='__main__':
    main()

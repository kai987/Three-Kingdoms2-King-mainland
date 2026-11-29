"""Run the frozen V3062 controls and candidates through real public advancement."""
from argparse import ArgumentParser
from collections import Counter
from contextlib import contextmanager, ExitStack
from copy import deepcopy
from dataclasses import asdict
import fcntl
import gzip
from hashlib import sha256
import inspect
import json
from pathlib import Path
import resource
import sys
from time import monotonic, process_time

REPO = Path.cwd()
sys.path[:0] = [str(REPO/'tools/economy-balance'),str(REPO/'source')]
from common import Catalog, HeadlessCampaign, to_json
from remake import army_ration_budget, city_economy, march_supply, node_refill, winter_travel
from remake.campaign import digest
from v305_observe import Recorder, save, strategy
from v3052_probe import command_row, open_game
from v3055_capture import freeze
from v3055_replay import OriginalStream
from v3056_observation import ObservationAttempt, observer_receipt
from v306_run import runtime, Tee, write_line

MODE_ID = 5
MAXIMUM = 418


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def read(path):
    return json.loads(path.read_bytes())


def today_boundary(book):
    # Preserve the true tail of the carried journey. Blank or elapsed return
    # days cannot become new outbound zero movement days.
    streak = 0
    for period in reversed(book['periods']):
        for bill in reversed(period['days']):
            if bill is None or bill[2]:
                return streak
            streak += 1
    return streak


def snapshot(game, *, recorder=None, requests_known=False):
    state=game.state
    ext=state.extension
    units=[]
    for kind,rows in [('march',ext['travel']['marches']),('convoy',ext['logistics']['convoys'])]:
        for row in rows:
            journeys=row['journeys'] if kind=='convoy' else [row]
            stages=[]
            for journey in journeys:
                quote,book=journey['quote'],journey['supply']
                stages.append(dict(source=journey['source'],target=journey['target'],path=quote['path'],
                    roads=[p['id'] for p in quote['routes']], days=quote['days'], start=book['start_tick'],
                    tick=book['clock_tick'], work=winter_travel.work(book),
                    reached=book['route_days']>=quote['days'],city=march_supply.current_city(journey),
                    previous_zero_days=today_boundary(book), shortage_streak=book['shortage_streak'],
                    retreat_requested=book['retreat_requested'], remaining=book['remaining'], credit=book['credit_units'],
                    loaded=book['loaded'],received=book['received'],consumed=book['consumed'],losses=book['lost'],
                    book_sha256=digest(book)))
            units.append(dict(kind=kind,id=row['id'],owner=row['owner'],officers=list(row['officers']),
                mission=row.get('mission'),creation=row['source'],initial_target=row['target'],
                start_phase=row['status'],journeys=stages,
                cargo=row.get('cargo'),relief=row.get('relief'), army_target=row.get('target_march'),
                returning=row['status']=='returning', road_relief=row.get('road_relief')))
    requests = (freeze({ident:{k:v for k,v in vars(episode).items() if k!='observer'}
                       for ident,episode in recorder.armies.open.items()}) if requests_known else None)
    return deepcopy(dict(turn=state.turn, phase=state.phase,date=[state.year,state.month,state.day],
        walls={k:dict(owner=c.owner,grain=c.grain,gold=c.gold,reserves=c.reserves)
               for k,c in state.cities.items()},units=units,
        soldiers=state.soldiers, rng=game.to_dict()['rng'],world=digest(game.to_dict()),
        live_factions=sorted({c.owner for c in state.cities.values()}-{'neutral'}),
        rule=ext.get(node_refill.FIELD), army_rule=ext.get(army_ration_budget.FIELD),
        postings=ext.get('ai_supply_nodes',[]), route_responsibilities=ext.get('route_safety',{}),
        observed_open_requests=requests, observed_history_available=requests_known,
        open_battle=state.battle is not None))


class LocalRecorder(Recorder):
    """A window starting at a committed save with no historical observer state."""
    def __init__(self,output,start):
        super().__init__(output)
        self.audit.command_sequence=start

    def military_event(self, kind, episode, tick, **fields):
        # Such episode counters would only describe a partially observed past.
        # The window analyzer consumes real carried missions and legal receipts.
        pass


class Capture:
    def __init__(self):
        self.pending=None
        self.failed_counts={}
        self.last_counts={}
        self.settlement=city_economy.settle_turn_grain.__code__
        lines,first=inspect.getsourcelines(city_economy.settle_turn_grain)
        self.before_loss=next(first+i for i,s in enumerate(lines) if s.strip()=='lost = loss(city.reserves)')
        self.after_loss=next(first+i for i,s in enumerate(lines) if s.strip()=='if city.owner == state.player:')

    @contextmanager
    def installed(self):
        monitor=sys.monitoring
        monitor.use_tool_id(MODE_ID,'tk2-v3062-payment-observation')
        meal=march_supply._meal.__code__
        settlement=self.settlement
        try:
            monitor.register_callback(MODE_ID,monitor.events.PY_RETURN,self.meal)
            monitor.register_callback(MODE_ID,monitor.events.LINE,self.city)
            monitor.set_local_events(MODE_ID,meal,monitor.events.PY_RETURN)
            monitor.set_local_events(MODE_ID,settlement,monitor.events.LINE)
            yield
        finally:
            monitor.set_local_events(MODE_ID,meal,0)
            monitor.set_local_events(MODE_ID,settlement,0)
            monitor.register_callback(MODE_ID,monitor.events.PY_RETURN,None)
            monitor.register_callback(MODE_ID,monitor.events.LINE,None)
            monitor.free_tool_id(MODE_ID)

    def command(self, invoke, *, number, ledger_position):
        need(self.pending is None,'nested sidecar')
        self.number,self.position=number,ledger_position
        self.pending=[]
        self.garrison=None
        try:
            invoke()
            need(self.garrison is None,'unfinished garrison episode')
            self.last_counts=dict(rows=len(self.pending))
            return self.pending
        except BaseException:
            self.failed_counts=dict(discarded_rows=len(self.pending))
            raise
        finally:
            self.pending=self.garrison=self.position=None

    def append(self,kind,row):
        self.pending.append(dict(kind=kind,commit=self.number,ordinal=len(self.pending)+1,
                                 ledger_anchor=self.position(),**row))

    def meal(self,code,offset,actual):
        if self.pending is None:
            return
        frame=sys._getframe(1)
        parent=frame.f_back
        if parent.f_code is not march_supply_code:
            return
        d=frame.f_locals
        m=parent.f_locals
        row,supply=m['unit'],d['supply']
        used,missing=actual
        position=supply['winter']['work'] if 'winter' in supply else supply['route_days']*winter_travel.QUANTA
        state=m['state']
        payload=dict(tick=m['tick'],phase=state.phase,date=[state.year,state.month,state.day],
            unit_kind=m['unit_kind'],unit=row['id'],owner=row['owner'],officers=list(row['officers']),
            source=m['journey']['source'],target=m['journey']['target'],route=m['quote']['path'],
            start=supply['start_tick'],status=row.get('status'),city=m['city_id'],
            position_before=m['position'],position_after=position,moved=m['moved'],
            units=d['units'],D=d['divisor'],rate=d['weighted'],charge=d['charge'],
            before_credit=d['prior'],after_credit=supply['credit_units'],
            bag_before_meal=supply['remaining']+used,bag_after=supply['remaining'],paid=used,
            missing_scaled=missing,basic_weight=m['leg_budget'],planned_weight=m['budget'],
            optional_budget=max(0,m['budget']-m['leg_budget']),
            shortage_streak=supply['shortage_streak'],retreat_before=m.get('retreat_before_meal'),
            retreat_after=supply['retreat_requested'],hold=bool(row.get('hold')),road_order=m['road_motion'] is not None,
            enough=m['enough'], blocked=bool(m['blocked']),frost=m['frost'],
            refill=m['refill'],price=freeze(m.get('projected')))
        new=m.get('node_decision')
        if new is not None:
            pool,cap,basic,daily,blocker,stop_rate=new
            draw=m['refill']['actual_received_grain']
            payload['node']=dict(city_meal=asdict(pool.meal),own=pool.own,other=pool.other,
                 legally_honored=pool.honored,free=pool.free,available=cap,
                 basic_deficit=basic,meal_deficit=daily,stop_rate=stop_rate,blocker=blocker,
                 actual_reserved=min(draw,pool.honored),actual_free=max(0,draw-pool.honored),
                 outstanding_booking=pool.own-min(draw,pool.honored))
        self.append('actual_unit_meal',payload)

    def city(self,code,line):
        if self.pending is None or line not in (self.before_loss,self.after_loss):
            return
        loc=sys._getframe(1).f_locals
        state,city=loc['state'],loc['city']
        counts=dict(active={str(key):state.officers[key].troops for key in loc['stationed']},
                    reserves=city.reserves,population=loc['development']['population'] if loc['development'] else 0)
        if line==self.before_loss:
            self.garrison=counts
        else:
            need(self.garrison is not None,'garrison observation without opening roster')
            self.append('actual_city_loss',dict(tick=state.turn*10,city=city.id,owner=city.owner,
                before=self.garrison,after=counts,due=loc['required'],missing=loc['missing'],actual_lost=loc['lost']))
            self.garrison=None


march_supply_code=march_supply.advance_unit.__code__


class Budget:
    """Persistent evidence for every entered advancement call, including failures."""
    def __init__(self,path,run,limit):
        self.path,self.run,self.limit=path,run,limit

    def add(self,index):
        with self.path.open('a+',encoding='utf8') as stream:
            fcntl.flock(stream,fcntl.LOCK_EX)
            stream.seek(0)
            entries=[json.loads(row) for row in stream]
            count=sum(row['run']==self.run for row in entries)
            need(len(entries)<MAXIMUM and count<self.limit,('advancement budget',self.run,count))
            write_line(stream,dict(run=self.run,call_in_track=count+1,command=index))
            stream.flush()


def observed(game,recorder,output,start,stop,plan,protocol,budget,known=None,comparison=None,checkpoint=None):
    output.mkdir(parents=True,exist_ok=False)
    cap=Capture()
    run=dict(status='failed',start=start,stop=stop,attempted=0,commands=[],rules={k:game.state.extension.get(k)
              for k in (army_ration_budget.FIELD,node_refill.FIELD)},engine=runtime(),protocol_sha256=sha(protocol))
    attempt=ObservationAttempt(recorder,cap)
    attempt.completed=start
    try:
        with ExitStack() as stack:
            stack.enter_context(recorder.installed())
            stack.enter_context(cap.installed())
            extra=stack.enter_context(gzip.open(output/'actual-meals.jsonl.gz','wt',encoding='utf8',compresslevel=3))

            def begin(n):
                if comparison:
                    comparison.begin(n)

            def commit(n,rows):
                actual=command_row(game,'observe_turn')
                if comparison:
                    comparison.finish()
                    want=known['commands'][n-1]
                    need(all(actual[k]==want[k] for k in ('action','turn','state','rng')),('old world/RNG',n))
                for line in rows:
                    write_line(extra,line)
                run['commands'].append(dict(index=n,**actual,diagnostic_rows=len(rows),
                    ordered_history=comparison.commands[n] if comparison else None))
                return actual

            for n in range(start+1,stop+1):
                budget.add(n)
                run['attempted']+=1
                attempt.command(game,'observe_turn',{},begin=begin,commit=commit)
                if checkpoint is not None and n==64:
                    checkpoint(game,recorder)
                if n==stop or n%16==0:
                    print(budget.run,n,flush=True)
            if comparison:
                comparison.verify_terminal()
                run.update(prior_records=comparison.events, prior_bytes_sha256=comparison.archive_hash.hexdigest(),
                           prior_canonical_sha256=comparison.stream_hash.hexdigest(),
                           key_order_only_differences=comparison.encoding_only_differences)
            need(not recorder.audit.errors,'real warehouse postings do not close')
        to_json(output/'terminal-assets.json',snapshot(game,recorder=recorder,
                requests_known=not isinstance(recorder,LocalRecorder)))
        save(game,output/'terminal.save.json.gz')
        run['status']='complete'
    except BaseException as exc:
        run.update(error=repr(exc),failure=attempt.failure)
        raise
    finally:
        failure=attempt.failure
        run.update(sealed=attempt.completed-start,committed=attempt.completed-start+int(bool(failure and failure['game_advanced'])),
            rolled_back=int(bool(failure and failure['stage']=='game_and_legacy_output' and not failure['game_advanced'])),
            observer_uninstalled=sys.monitoring.get_tool(MODE_ID) is None)
        to_json(output/'receipt.json',run)
    return run


def config(plan,old,which,enabled):
    case=old['cases'][which]
    game=HeadlessCampaign(Catalog(REPO/f"game/data/campaigns/{case['scenario']}.json"),record_journal=False)
    params=dict(old['configuration'],seed=case['seed'],route_safety_mode=old['arms'][case['arm']],
                **{army_ration_budget.FIELD:306})
    if enabled:
        params[node_refill.FIELD]=3062
    game.command('new',params,0)
    return game


def same_open(game,original,which):
    reference=open_game('208-10',original/'opening.save.json.gz')
    current=game.to_dict()
    current['extension'].pop(node_refill.FIELD,None)
    need(current==reference.to_dict(),(which,'original opening mismatch'))


def copy_observer(recorder):
    # The bound callbacks and every nested episode belong to the fork,
    # verified by the inherited receipt that checks both equal values and ownership.
    before=observer_receipt(recorder)
    clone=deepcopy(recorder,{id(recorder.stream):None})
    need(observer_receipt(clone)==before,'cloned observation has changed')
    return clone,before


def paired(archive,out,which,plan,protocol,old,budget_path):
    origin=archive/'raw'/f'{which}-on'
    known=read(origin/'execution.json')
    game=config(plan,old,which,False)
    same_open(game,origin,which)
    need(command_row(game,'new')==known['opening'],'original new command receipt')
    path=out/which
    path.mkdir()
    fork_path=path/'boundary-64.save.json.gz'
    clone=[]
    opening=None

    def checkpoint(game,recorder):
        nonlocal opening
        snapshot_before=snapshot(game,recorder=recorder,requests_known=True)
        save(game,fork_path)
        opening=snapshot_before
        to_json(path/'boundary-64-assets.json',snapshot_before)
        fork,identity=copy_observer(recorder)
        to_json(path/'boundary-64-observer.json',dict(source=identity,fork=observer_receipt(fork)))
        clone.append(fork)

    with gzip.open(origin/'events.jsonl.gz','rt',encoding='utf8') as raw:
        compare=OriginalStream(raw)
        sink=Tee()
        sink.comparison=compare
        recorder=Recorder(sink)
        to_json(path/'opening-assets.json',snapshot(game,recorder=recorder,requests_known=True))
        observed(game,recorder,path/'B',0,72,plan,protocol,Budget(budget_path,f'{which}-B',72),
                 known=known,comparison=compare,checkpoint=checkpoint)
    need(game.to_dict()==open_game('208-10',origin/'terminal.save.json.gz').to_dict(),'old terminal save mismatch')
    # When the actual legacy event stream is identical, keep a pointer and
    # its exact hash, rather than duplicate the old warehouse/operation rows.
    to_json(path/'B'/'ordered-events-reference.json',dict(member=f'raw/{which}-on/events.jsonl.gz',
               archive=plan['v306_archive'],sha256=sha(origin/'events.jsonl.gz')))
    game=open_game('208-10',fork_path)
    need(digest(game.to_dict())==opening['world'],'reloaded committed state differs')
    node_refill.configure(game.state,3062)
    normalized=game.to_dict()
    del normalized['extension'][node_refill.FIELD]
    need(digest(normalized)==opening['world'],'C window differs by more than its declared flag')
    carried=clone[0]
    to_json(path/'C-window-opening-assets.json',snapshot(game,recorder=carried,requests_known=True))
    with_event_file(game,carried,path/'C-window',64,72,plan,protocol,Budget(budget_path,f'{which}-C-local',8))


def with_event_file(game,recorder,out,start,stop,plan,protocol,budget):
    # An independent file is bound only after opening-state verification.
    temp=out.with_suffix('.events.tmp.gz')
    with gzip.open(temp,'wt',encoding='utf8',compresslevel=3) as sink:
        recorder.stream=sink
        try:
            observed(game,recorder,out,start,stop,plan,protocol,budget)
        finally:
            recorder.stream=None
    temp.rename(out/'events.jsonl.gz')


def local(archive,out,which,plan,protocol,old,budget_path):
    case=old['cases'][which]
    start,stop=case['start'],case['end']
    origin=archive/'raw'/f'{which}-on'
    verified=read(origin/'execution.json')['prefix']['boundary']
    original=origin/f'boundary-{start}.save.json.gz'
    path=out/which
    path.mkdir()
    armed=None
    for arm in ('B','C-window'):
        game=open_game('208-10',original)
        need(digest(game.to_dict())==verified['world'] and army_ration_budget.FIELD not in game.state.extension,
             (which,'original pre-306 boundary mismatch'))
        army_ration_budget.configure(game.state,306)
        if arm=='B':
            armed=digest(game.to_dict())
        else:
            node_refill.configure(game.state,3062)
            normalized=game.to_dict()
            del normalized['extension'][node_refill.FIELD]
            need(digest(normalized)==armed,'local control and candidate opening differ')
        recorder=LocalRecorder(None,start)
        to_json(path/f'{arm}-opening-assets.json',snapshot(game))
        with_event_file(game,recorder,path/arm,start,stop,plan,protocol,Budget(budget_path,f'{which}-{arm}',stop-start))


def natural(archive,out,which,plan,protocol,old,budget_path):
    gates=read(out.parent/'summary/checks/effects.json')
    need(gates['local_effect']=='passed' and gates['protocol_sha256']==sha(protocol),'local prerequisites not passed')
    game=config(plan,old,which,True)
    same_open(game,archive/'raw'/f'{which}-on',which)
    path=out/which
    recorder=Recorder(None)
    to_json(path/'C-natural-opening-assets.json',snapshot(game,recorder=recorder,requests_known=True))
    with_event_file(game,recorder,path/'C-natural',0,72,plan,protocol,Budget(budget_path,f'{which}-C-natural',72))


def performance(out,which,arm,plan,protocol,budget_path):
    checkpoint=out/which/'boundary-64.save.json.gz'
    run='performance-'+which+'-'+arm
    ledger=Budget(budget_path,run,7)
    catalog=Catalog(REPO/'game/data/campaigns/208-10.json')
    with gzip.open(checkpoint,'rt',encoding='utf8') as src:
        checkpoint_bytes=src.read()
    source=out/which/(run+'.json')
    need(not source.exists(),source)
    receipt=dict(status='failed',run=run,input_sha256=sha(checkpoint),frozen=sha(protocol),engine=runtime(),samples=[])
    committed=0
    try:
        for index in range(7):
            cpu,wall=process_time(),monotonic()
            game=HeadlessCampaign(catalog,record_journal=False)
            game.load_save(json.loads(checkpoint_bytes),0)
            if arm=='C':
                node_refill.configure(game.state,3062)
            restore_cpu,restore_wall=process_time()-cpu,monotonic()-wall
            ledger.add(65)
            cpu,wall=process_time(),monotonic()
            game.command('observe_turn',{},game.revision)
            committed+=1
            result=json.dumps(game.export_save(compact=True),ensure_ascii=False,separators=(',',':')).encode()
            elapsed_cpu,elapsed_wall=restore_cpu+process_time()-cpu,restore_wall+monotonic()-wall
            receipt['samples'].append(dict(n=index,warmup=index==0,cpu=elapsed_cpu,wall=elapsed_wall,
                restore_cpu=restore_cpu,restore_wall=restore_wall,
                rss_raw=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,bytes=len(result),
                save_sha256=sha256(result).hexdigest(),world=digest(game.to_dict()),rng=game.to_dict()['rng']))
        need(len({x['world'] for x in receipt['samples']})==1 and
             len({x['save_sha256'] for x in receipt['samples']})==1,'timing repeats changed trajectory')
        receipt['status']='complete'
    except BaseException as exc:
        receipt['issue']=repr(exc)
        raise
    finally:
        receipt.update(committed=committed,sealed=len(receipt['samples']), rss_unit='bytes' if sys.platform=='darwin' else 'KiB')
        to_json(source,receipt)


def main():
    cli=ArgumentParser(description=__doc__)
    cli.add_argument('archive',type=Path)
    cli.add_argument('out',type=Path)
    cli.add_argument('protocol',type=Path)
    cli.add_argument('mode',choices=('paired','local','natural','performance','preflight'))
    cli.add_argument('which',choices=('N2','N3','190','219'))
    cli.add_argument('--arm',choices=('B','C'))
    args=cli.parse_args()
    root=args.archive.resolve()
    out=args.out.resolve()
    protocol=args.protocol.resolve()
    plan=read(protocol)
    checks=runtime()
    for key in ('source','game','backend','native_sha256','hash_seed'):
        need(checks[key]==plan['engine'][key],(key,checks[key],plan['engine'][key]))
    plan_repo=protocol.parents[4]
    import subprocess
    committed=subprocess.check_output(['git','-C',str(plan_repo),'show','HEAD:'+protocol.relative_to(plan_repo).as_posix()])
    need(committed==protocol.read_bytes(),'historical plan must be committed before advancing')
    for path,value in plan['original_files'].items():
        need(sha(root/path)==value,(path,'original input checksum'))
    old=read(root/'summary/checks/frozen-protocol.json')
    if args.mode=='preflight':
        if args.which.startswith('N'):
            same_open(config(plan,old,args.which,False),root/'raw'/f'{args.which}-on',args.which)
        else:
            case=old['cases'][args.which]
            fixture=root/'raw'/f'{args.which}-on'/f"boundary-{case['start']}.save.json.gz"
            need(open_game('208-10',fixture).state.turn==case['start']+1,'bad boundary clock')
        print(args.which,'preflight, zero advancement calls')
        return
    out.mkdir(parents=True,exist_ok=True)
    budget_path=out/'entered-advances.jsonl'
    with strategy(211):
        if args.mode=='performance':
            need(args.arm is not None, 'performance arm')
            performance(out,args.which,args.arm,plan,protocol,budget_path)
        else:
            actions={'paired':paired,'local':local,'natural':natural}
            actions[args.mode](root,out,args.which,plan,protocol,old,budget_path)


if __name__=='__main__':
    main()

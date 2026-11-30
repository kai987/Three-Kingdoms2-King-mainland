"""Run the frozen V307 windows or isolated single-turn timing samples."""
from argparse import ArgumentParser
from contextlib import ExitStack, contextmanager
from copy import deepcopy
import fcntl
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, process_time, time_ns
from unittest.mock import patch

from common import Catalog, HeadlessCampaign, ROOT, to_json
from remake import logistics_strategy, march_supply, node_wait, route_observation
from remake.campaign import digest
from v3052_probe import command_row
from v3056_observation import ObservationAttempt
from v305_observe import Recorder, save, strategy
from v306_run import runtime, write_line
from v305_verify import read_save

PROTOCOL_DIR = ROOT/'docs/node-wait-decision-v307'
sys.path.insert(0,str(PROTOCOL_DIR))
from evaluate import pinned_tool, read


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def git(*argv):
    return subprocess.check_output(['git','-C',str(ROOT),*argv])


def sha(data):
    return sha256(data).hexdigest()


def protocol():
    source = PROTOCOL_DIR/'protocol.json'
    return read(source),sha(source.read_bytes())


def freeze(output, plan, protocol_sha):
    output.mkdir(parents=True,exist_ok=True)
    require(not git('status','--porcelain'), 'Freeze requires a clean source worktree')
    for key,value in plan['input_hashes'].items():
        require(sha((ROOT/key).read_bytes())==value,('scenario input',key))
    boundary = {}
    verified = {}
    inputs = output/'inputs'
    inputs.mkdir(exist_ok=False)
    for version,archive in plan['archives'].items():
        members={}
        for path,signed in archive['members'].items():
            data=git('show',f"{archive['commit']}:{archive['root']}/{path}")
            actual=sha(data)
            require(actual==signed,(archive['root'],path))
            members[path]=dict(sha256=actual,bytes=len(data))
            if version=='v3062' and path.startswith('raw/'):
                dest=inputs/Path(path).relative_to('raw')
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(data)
        verified[version]=dict(commit=archive['commit'],members=members)
    for case in plan['cases']:
        raw=inputs/case
        book=read(raw/'boundary-64-assets.json')
        state,checksum,_=read_save(raw/'boundary-64.save.json.gz',
            dict(plan['cases'][case],scenario=plan['scenario']))
        require(digest(state)==book['world'] and state['turn']==65 and state['phase']=='city',('pinned state',case))
        boundary[case]=dict(world=book['world'],checksum=checksum,
            save_sha256=sha((raw/'boundary-64.save.json.gz').read_bytes()),
            observed_open_requests=book['observed_open_requests'],observer_episode_history=None)
    engine=runtime()
    require(engine['backend']==plan['backend'] and engine['hash_seed']==plan['hash_seed'],engine)
    sources=['tools/economy-balance/v307_run.py','tools/economy-balance/v307_observation_format.py',
             'docs/node-wait-decision-v307/evaluate.py','docs/node-wait-decision-v307/protocol.json']
    to_json(output/'execution-freeze.json',dict(engine=engine,protocol_sha256=protocol_sha,boundary=boundary,
        archive_reuse=verified,analysis={name:sha((ROOT/name).read_bytes()) for name in sources}))


class AdvanceBudget:
    def __init__(self, root, stage, case, arm, config, identity, attempt):
        self.path=root/'advancement.jsonl'
        self.stage,self.case,self.arm=stage,case,arm
        self.stage_limits=config['budget']
        self.frozen,self.attempt=identity,attempt

    def entered(self, index, ident, game):
        with self.path.open('a+',encoding='utf8') as file:
            fcntl.flock(file,fcntl.LOCK_EX)
            file.seek(0)
            rows=[json.loads(line) for line in file if line.strip()]
            entries=[r for r in rows if r['phase']=='entered']
            caps={'local':8,'natural':72,'performance':7}
            stage_entries=[r for r in entries if r['stage']==self.stage and r['attempt']==self.attempt]
            limit=self.stage_limits[self.stage if self.attempt==1 else 'one_technical_retry_max']
            require(len(stage_entries)<limit and len(entries)<self.stage_limits['hard'],
                    ('stage advancement cap',self.stage,self.attempt))
            group=[r for r in stage_entries if (r['case'],r['arm'])==(self.case,self.arm)]
            require(len(group)<caps[self.stage],('arm advancement cap',self.stage,self.case,self.arm))
            row=dict(stage=self.stage,case=self.case,arm=self.arm,index=index,attempt=self.attempt,call=len(group)+1,
                     ident=ident,phase='entered',time_ns=time_ns(),action='observe_turn',
                     commit=self.frozen['engine']['commit'],protocol_sha256=self.frozen['protocol_sha256'],
                     before=dict(turn=game.state.turn,revision=game.revision))
            write_line(file,row)
            file.flush()
        return row

    def status(self, entered, phase, game, **more):
        row=dict(entered,phase=phase,time_ns=time_ns(),
                 after=dict(revision=game.revision,turn=game.state.turn),**more)
        with self.path.open('a',encoding='utf8') as file:
            fcntl.flock(file,fcntl.LOCK_EX)
            write_line(file,row)
            file.flush()


def open_game(root,plan,case,arm,stage,catalog):
    game=HeadlessCampaign(catalog,record_journal=False)
    if stage=='natural':
        with strategy(plan['cases'][case]['strategy']):
            game.command('new',dict(plan['configurations'],seed=plan['cases'][case]['seed'],
                                    **plan['arms'][arm]),0)
        return game, digest(game.to_dict())
    path=root/'inputs'/case/'boundary-64.save.json.gz'
    state,_,catalog_sha=read_save(path,dict(plan['cases'][case],scenario=plan['scenario']))
    base=state['extension']
    require(base.get('army_ration_budget_rules_version')==306 and
            not set(plan['arms']['D'])&base.keys(), ('input arm',case))
    base.update(plan['arms'][arm])
    value=dict(format='three-kingdoms-remake-save',version=2,catalog_sha256=catalog_sha,
               scenario=catalog.data['id'],state=state)
    game.load_save(dict(value,checksum=digest(value)),0)
    require(game.to_dict()==state,('loaded input differs',case,arm))
    return game,sha(path.read_bytes())


class WindowRecorder(Recorder):
    def __init__(self, stream, start):
        super().__init__(stream)
        self.audit.command_sequence=start

    def military_event(self,kind,episode,tick,**fields):
        # The old episode state is unknown at command 64. Raw observations
        # in the new window remain recorded without promoting old episodes.
        self.write('v307_window_request',dict(event=kind,tick=tick,army=episode.army_id,owner=episode.owner,**fields))

    @contextmanager
    def installed(self):
        real_march=route_observation.march

        def march(state,row,action,**values):
            result=real_march(state,row,action,**values)
            if action=='departed':
                self.write('v307_created_kind',dict(unit_id=row['id'],owner=row['owner'],
                                                    mission_kind=row['mission']['kind']))
            return result

        def observed(kind,row):
            if (kind in ('city_meal_settled','unit_meal_settled','relief_handoff','relief_cancelled',
                         'relief_replanned','forecast_requote','staging_node')
                    or kind.startswith(('road_','node_wait_','military_','army_relief_'))):
                self.write(kind,row)

        with super().installed(), patch.object(route_observation,'march',march), logistics_strategy.observing(observed):
            yield


def snapshot(game,old,root,case,stage,ident):
    state=game.state
    raw=old.snapshot(game)
    live={row['id']:row for row in state.extension['travel']['marches']}
    for saved in raw['units']:
        if saved['kind']!='march':
            continue
        entry=live[saved['id']]
        original=entry['history'][0] if entry['history'] else entry
        st=original['supply']['start_tick']
        saved['original_identity']=[entry['owner'],st,sorted(original['departure_troops']),
            entry['mission']['source'],entry['mission']['target'],original['quote']['path'],
            'battle_return' if 'battle_return' in entry else entry['mission']['kind']]
        saved['journeys'][-1]['physical_tick']=(march_supply._completion_tick(entry['supply'],entry['quote']['days'])
                                                 if saved['journeys'][-1]['reached'] else None)
    st=game.to_dict()
    for rule in ('node_wait_rules_version','node_refill_rules_version'):
        st['extension'].pop(rule,None)
    raw.update(input_sha256=ident,normalized_world=digest(st),observer_episode_history=None,
               people={k:dict(alive=o.alive,faction=o.faction_id,troops=o.troops)
                       for k,o in state.officers.items()})
    if stage=='local':
        raw['observed_open_requests']=read(root/'inputs'/case/'boundary-64-assets.json')['observed_open_requests']
    return raw


def observe(root,plan,case,arm,stage,identity,catalog,attempt):
    with TemporaryDirectory() as temporary:
        old=pinned_tool(ROOT,plan['archives']['v3062'],'summary/sources/v3062_run.py',Path(temporary))
        return observe_run(root,plan,case,arm,stage,identity,catalog,old,attempt)


def observe_run(root,plan,case,arm,stage,identity,catalog,old,ordinal):
    folder=root/stage/case/arm
    folder.mkdir(parents=True,exist_ok=False)
    budget=AdvanceBudget(root,stage,case,arm,plan,identity,ordinal)
    game,input_sha=open_game(root,plan,case,arm,stage,catalog)
    start,stop=plan['cases'][case][f'{stage}_commands']
    opening=snapshot(game,old,root,case,stage,input_sha)
    if stage=='local':
        require(opening['normalized_world']==identity['boundary'][case]['world'],('opening normalization',case,arm))
    to_json(folder/'opening-assets.json',opening)
    save(game,folder/'opening.save.json.gz')
    receipt=dict(status='failed',engine=identity['engine'],input_sha256=input_sha,
                 protocol_sha256=identity['protocol_sha256'],commands=[],attempted=0,committed=0,sealed=0,
                 rolled_back=0,normal_terminal=None,attempt=ordinal)
    attempt=None
    try:
        with ExitStack() as stack:
            events=stack.enter_context(gzip.open(folder/'events.jsonl.gz','wt',encoding='utf8',compresslevel=3))
            meals=stack.enter_context(gzip.open(folder/'actual-meals.jsonl.gz','wt',encoding='utf8',compresslevel=3))
            rec=WindowRecorder(events,start-1)
            capture=old.Capture()
            stack.enter_context(rec.installed())
            stack.enter_context(capture.installed())
            stack.enter_context(strategy(plan['cases'][case]['strategy']))
            attempt=ObservationAttempt(rec,capture)
            attempt.completed=start-1

            for index in range(start,stop+1):
                entry=budget.entered(index,input_sha,game)
                revision=game.revision
                receipt['attempted']+=1

                def commit(number, rows):
                    receipt['committed']+=1
                    budget.status(entry,'committed',game)
                    for row in rows:
                        write_line(meals,row)
                    meals.flush()
                    events.flush()
                    actual=command_row(game,'observe_turn')
                    receipt['commands'].append(dict(index=number,diagnostic_rows=len(rows),**actual))
                    return actual

                try:
                    attempt.command(game,'observe_turn',{},begin=lambda _:None,commit=commit)
                except BaseException as exc:
                    if game.revision==revision:
                        receipt['rolled_back']+=1
                        budget.status(entry,'rolled_back',game)
                    elif attempt.stage!='evidence_commit':
                        receipt['committed']+=1
                        budget.status(entry,'committed',game)
                    budget.status(entry,'failed',game,error=repr(exc),observer=attempt.failure)
                    raise
                receipt['sealed']+=1
                budget.status(entry,'sealed',game)
                if game.state.phase=='finished':
                    receipt['normal_terminal']=dict(turn=game.state.turn,
                        reason=(game.state.extension['events']['items'][-1] if game.state.extension['events']['items'] else None))
                    break
            require(not rec.audit.errors,'Real warehouse postings do not close')
        save(game,folder/'terminal.save.json.gz')
        terminal=snapshot(game,old,root,case,stage,input_sha)
        terminal['observed_open_requests']=None
        to_json(folder/'terminal-assets.json',terminal)
        receipt['status']='complete'
    except BaseException as exc:
        receipt.update(error=repr(exc),failure=attempt.failure if attempt else None)
        raise
    finally:
        receipt['observer_uninstalled']=sys.monitoring.get_tool(old.MODE_ID) is None
        to_json(folder/'receipt.json',receipt)


def time_arm(root,plan,case,arm,identity,catalog,attempt):
    folder=root/'performance'/case
    folder.mkdir(parents=True,exist_ok=True)
    out=folder/f'{arm}.json'
    require(not out.exists(),out)
    budget=AdvanceBudget(root,'performance',case,arm,plan,identity,attempt)
    receipt=dict(status='failed',engine=identity['engine'],protocol_sha256=identity['protocol_sha256'],samples=[],attempt=attempt)
    last=dict()
    real=node_wait.Batch.apply

    def count(batch,row):
        result=real(batch,row)
        last.update(batch.counts)
        return result

    try:
        with strategy(plan['cases'][case]['strategy']),patch.object(node_wait.Batch,'apply',count):
            for n in range(1+plan['performance']['samples']):
                last.clear()
                start_cpu,start_wall=process_time(),monotonic()
                game,source=open_game(root,plan,case,arm,'local',catalog)
                load_cpu,load_wall=process_time()-start_cpu,monotonic()-start_wall
                entry=budget.entered(65,source,game)
                start_cpu,start_wall=process_time(),monotonic()
                before=game.revision
                marked=False
                try:
                    game.command('observe_turn',{},game.revision)
                    value=json.dumps(game.export_save(compact=True),ensure_ascii=False,separators=(',',':')).encode()
                    cpu,wall=load_cpu+process_time()-start_cpu,load_wall+monotonic()-start_wall
                    budget.status(entry,'committed',game)
                    marked=True
                    receipt['samples'].append(dict(sample=n,warmup=n==0,cpu=cpu,wall=wall,load_cpu=load_cpu,
                        rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024),
                        counters=dict(last),input_sha256=source,save_sha256=sha(value),world=digest(game.to_dict()),
                        rng=game.to_dict()['rng']))
                    budget.status(entry,'sealed',game)
                except BaseException as exc:
                    if game.revision==before:
                        budget.status(entry,'rolled_back',game)
                    elif not marked:
                        budget.status(entry,'committed',game)
                    budget.status(entry,'failed',game,error=repr(exc))
                    raise
        require(len({s['save_sha256'] for s in receipt['samples']})==1,'Non-deterministic timing sample')
        receipt['status']='complete'
    except BaseException as exc:
        receipt['error']=repr(exc)
        raise
    finally:
        to_json(out,receipt)


def retry_once(out,stage,case,arm,justification):
    """Preserve the failed unit and allow exactly one same-input technical rerun."""
    folder=out/stage/case/arm
    measured=stage=='performance'
    if measured:
        folder=folder.with_suffix('.json')
    prior=read(folder if measured else folder/'receipt.json')
    require(prior['status']=='failed' and prior['attempt']==1 and bool(prior.get('error')),
            'Only a recorded technical failure qualifies for a retry')
    with (out/'technical-retry.json').open('x',encoding='utf8') as file:
        json.dump(dict(stage=stage,case=case,arm=arm,justification=justification,prior=prior.get('failure'),
                       error=prior['error'],protocol_sha256=prior['protocol_sha256']),file)
    failed=out/'retained-failures'
    failed.mkdir(exist_ok=True)
    suffix='.json' if measured else ''
    folder.rename(failed/f'{stage}-{case}-{arm}-attempt-1{suffix}')
    return 2


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=('freeze','local','natural','performance'))
    parser.add_argument('out',type=Path)
    parser.add_argument('--case',choices=('N2','N3'))
    parser.add_argument('--arm',choices=('B','P','D'))
    parser.add_argument('--technical-retry',metavar='JUSTIFICATION')
    args=parser.parse_args()
    plan,protocol_sha=protocol()
    if args.stage=='freeze':
        freeze(args.out,plan,protocol_sha)
        return
    identity=read(args.out/'execution-freeze.json')
    require(identity['engine']==runtime() and identity['protocol_sha256']==protocol_sha,'Execution differs from freeze')
    require(all(sha((ROOT/k).read_bytes())==v for k,v in identity['analysis'].items()),'Observation code differs from freeze')
    require(args.case is not None and args.arm is not None,'case and arm are required')
    if args.stage=='natural':
        gates=read(args.out/'summary'/'checks'/'local-gates.json')
        require(gates['protocol_sha256']==protocol_sha and gates['natural_allowed'],'Local or performance gate closed')
        require(args.arm!='P','Natural B/D only')
    catalog=Catalog(ROOT/f"game/data/campaigns/{plan['scenario']}.json")
    attempt=retry_once(args.out,args.stage,args.case,args.arm,args.technical_retry) if args.technical_retry else 1
    if args.stage=='performance':
        require(args.arm!='B','Performance P/D only')
        time_arm(args.out,plan,args.case,args.arm,identity,catalog,attempt)
    else:
        observe(args.out,plan,args.case,args.arm,args.stage,identity,catalog,attempt)


if __name__=='__main__':
    main()

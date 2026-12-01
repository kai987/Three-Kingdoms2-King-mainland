"""The single licensed T67 -> H68 observation. No report command can invoke it."""
from contextlib import ExitStack
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

from common import HeadlessCampaign,Catalog
from remake.campaign import digest,verified_save_content
from v3052_probe import command_row
from v3056_observation import ObservationAttempt
from v305_observe import strategy
from v306_run import runtime
from v3071_inputs import load_module
from v3072_evidence import frozen_member
from v3072_run import PreservedRecorder,preserve_capture,module_inventory
from v3073_protocol import config,exclusive
from v3073_run import SCOPE
from v3074_protocol import BASE,ROOT,P,bindings,get,git,file_identity,log,old,put,read_rows,require
from v3074_reader import FILES,preflight,verify
from v3074_trace import DecisionTrace


def run(retry=False):
    import json
    bindings()
    env=runtime()
    require(not git('status','--porcelain') and env['source']==P['source'] and env['game']==P['game'] and
            env['backend']=='rust' and env['hash_seed']=='0' and env['native_sha256']==P['native']['sha256'],'clean fixed producer')
    require(git('merge-base','HEAD',P['base']).decode().strip()==P['base'],'ancestry')
    prior=read_rows(BASE/'history.jsonl')
    count=sum(r['event']=='entered' for r in prior)
    require(count==int(retry) and not any(r['event']=='sealed' for r in prior),'historical budget closed')
    if retry:
        auth=get(BASE/'retry-authorization.json')
        previous=[r for r in prior if r['event']=='failed']
        require(len(previous)==1 and auth['failure']==previous[0] and auth['producer']==env['commit']
                and auth['category'] in {'capture','infrastructure'} and auth['root_cause'].strip(),
                'technical retry provenance')
    controls=[get(p) for p in sorted((BASE/'controlled').glob('*.json.gz'))]
    require(set(r['label'] for r in controls)==set(P['controlled']['labels']),'incomplete preflight')
    for backend in ('python','rust'):
        buy,=[r for r in controls if r['label']==backend+'-buy3']
        move,=[r for r in controls if r['label']==backend+'-move3' and '_auto_transfer_city' in r['calls']]
        require(buy['snapshots'][0]['world']==move['snapshots'][0]['world'] and
                buy['snapshots'][0]['point']['data']['order']==move['snapshots'][0]['point']['data']['order'] and
                not buy['marches'] and move['marches'] and not move['orders'] and
                move['review_blocked'] and not move['requoted'], 'wrong order or mismatched controlled opening')
    pair=[get(next((BASE/'controlled').glob('*-'+label+'.json.gz'))) for label in ('quiet','traced')]
    require(all(pair[0][k]==pair[1][k] for k in ('domain','save','rng','events','legacy','coverage','meals','calls')),'nontransparent')
    sem=preflight()
    folder=BASE/'history'/f'attempt-{count+1}'
    folder.mkdir(parents=True,exist_ok=False)
    envelope=old(67,'state.save.json.gz')
    game=HeadlessCampaign(Catalog(ROOT/'game/data/campaigns/208-10.json'),record_journal=False)
    game.load_save(envelope,0)
    state=game.to_dict()
    require(state==verified_save_content(envelope)['state'] and digest(state)==old(67,'actual-receipt.json')['actual']['state']
            and game.revision==1 and state['seed']==3 and state['extension']['domestic_transfer_rules_version']==3073,'opening')
    save=lambda k,v:put(folder/(k+'.json.gz'),v)
    save('opening',envelope)
    trace=None
    with TemporaryDirectory() as tmp,ExitStack() as stack:
        path=Path(tmp)/'capture.py'
        path.write_bytes(frozen_member(config()[1]['legacy_capture'],'summary/sources/v3062_run.py'))
        cap=preserve_capture(load_module('v3074_pinned_capture',path).Capture)
        stream=StringIO();rec=PreservedRecorder(stream,67);rec.unsealed=[];cap.unsealed=[]
        trace=DecisionTrace(SCOPE,lambda:rec.sequence)
        rec.armies.serial.update({int(k):v for k,v in sem['serial'].items()})
        attempt=ObservationAttempt(rec,cap);attempt.completed=67
        record={}
        def begin(n):
            require(n==68 and game.state.turn==68,'start')
            log('history','entered','H',producer=env['commit'],retry=retry)
            trace.begin('N3','T',68)
        def commit(n,meals):
            log('history','committed','H',turn=game.state.turn,revision=game.revision)
            record['meals']=meals
            record['coverage']=trace.end()
        try:
            stack.enter_context(strategy(211));stack.enter_context(rec.installed())
            stack.enter_context(cap.installed());stack.enter_context(trace.installed())
            attempt.command(game,'observe_turn',{},begin=begin,commit=commit)
        except BaseException as exc:
            log('history','failed','H',error=repr(exc))
            if game.revision==1:log('history','rolled_back','H')
            save('failure',dict(error=repr(exc),attempt=attempt.failure,points=trace.discard(),events=rec.unsealed,meals=cap.unsealed))
            raise
    try:
        save('events',list(map(json.loads,stream.getvalue().splitlines())))
        for k,v in record.items():save(k,v)
        save('save',game.export_save(compact=True))
        save('eligibility',trace.calls);save('sidecar',trace.rows)
        save('receipt',dict(producer=env['commit'],revision=[1,game.revision],actual=dict(index=68,
            diagnostic_rows=len(record['meals']),**command_row(game,'observe_turn'))))
        save('environment',dict(env,files=module_inventory(),prefix=sem,producer_diff=git('diff',P['previous_producer'],P['base'],'--','source').decode()))
        save('points',trace.materialize(game))
        put(folder/'seal.json',dict(kind='actual',command=68,producer=env['commit'],
            files={k:file_identity(folder/(k+'.json.gz')) for k in FILES}))
        log('history','sealed','H',seal=file_identity(folder/'seal.json'))
        put(folder/'analysis.json',verify(folder))
    except BaseException as exc:
        log('history','failed','H',error=repr(exc),after_commit=True)
        raise


if __name__=='__main__':
    with exclusive(BASE/'history-execution.lock'):
        run(sys.argv[1:]==['--retry'])

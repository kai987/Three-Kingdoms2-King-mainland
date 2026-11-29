"""Observe the two frozen D3 slices on the original engine and fail closed."""
from argparse import ArgumentParser
from contextlib import ExitStack, contextmanager
import dis
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic

PLAN_FILE = 'validation/v3061/summary/checks/diagnosis-plan.json'
FROZEN_AT = 'b70e8c7f29a595a35f4a552bb4c42ad3e115f43a'
TOOL_ID = 5


def choices(rows):
    return [dict(source=r['source'], target=r['target'], officers=list(r['officers']),
                 mode=r['mode'], survivors=r.get('survivors'), provision=r.get('provision'),
                 departure_turn=r.get('departure_turn'), arrival_turn=r.get('arrival_turn'),
                 march_id=r.get('march_id')) for r in rows]


def route(q):
    if q is None:
        return None
    return dict(path=list(q['path']), days=q['days'], route_ids=[r['id'] for r in q['routes']])


def treasury(city):
    return dict(id=city.id, owner=city.owner, grain=city.grain, gold=city.gold, reserves=city.reserves,
                roster=list(city.roster.officer_ids))


def force(state, ids):
    return [dict(id=i, troops=state.officers[i].troops,
                 health=state.officers[i].health, alive=state.officers[i].alive) for i in ids]


def books(state, owner):
    value = state.extension.get('command_books',{}).get('factions',{}).get(owner,{})
    return {k:value.get(k) for k in ('total','used')}


def site(frame):
    if frame is None:
        return None
    return dict(module=frame.f_globals['__name__'], function=frame.f_code.co_name, line=frame.f_lineno)


class DecisionCapture:
    def __init__(self, track, game):
        owner = track['required_owner']
        self.track,self.owner,self.pending = track,owner,None
        self.watched_cities = {city for path in track['relevant_pairs'] for city in path}
        self.failed_counts = self.last_counts = {}
        methods = ('army', 'quote', 'provisioned', 'war_budget', 'attack_option', 'attack_approaches',
                   'priority_targets', 'objective', 'plan', 'depart', 'reinforce')
        self.codes = {getattr(StrategicAI, name).__code__:name for name in methods}
        self.codes.update({command_books.can_spend.__code__:'can_spend',
                           historical_campaigns.allied.__code__:'allied',
                           military_budget.sortie.__code__:'actual_sortie_budget',
                           game._queue_march.__func__.__code__:'actual_departure'})
        self.lines = {
            StrategicAI.objective.__code__: {456:'target_window',467:'eligible_options',475:'power_gate',
                                            478:'timing_gate',518:'recovery_gate',528:'ranked_option'},
            StrategicAI.depart.__code__: {708:'pending_order',724:'remove_order',
                                          727:'reschedule_order',733:'depart_order'},
            StrategicAI.attack_option.__code__: {345:'below_attack_minimum',351:'unsafe_route',
                                                357:'below_surviving_minimum',
                                                360:'unfunded_option',364:'accepted_option'},
        }
        for code, values in self.lines.items():
            assert set(values) <= {line for _,line in dis.findlinestarts(code)}, (code.co_name, values)

    @contextmanager
    def installed(self):
        m = sys.monitoring
        m.use_tool_id(TOOL_ID,'tk2-v3061-original-decision-read-only')
        try:
            m.register_callback(TOOL_ID,m.events.PY_RETURN,self.returned)
            m.register_callback(TOOL_ID,m.events.LINE,self.executed)
            for code in self.codes:
                m.set_local_events(TOOL_ID,code,m.events.PY_RETURN | (m.events.LINE if code in self.lines else 0))
            yield
        finally:
            for code in self.codes:
                m.set_local_events(TOOL_ID,code,0)
            m.register_callback(TOOL_ID,m.events.PY_RETURN,None)
            m.register_callback(TOOL_ID,m.events.LINE,None)
            m.free_tool_id(TOOL_ID)

    def command(self, invoke, *, number, ledger_position):
        if self.pending is not None:
            raise ValueError('Nested capture')
        self.number, self.position = number, ledger_position
        self.pending = []
        try:
            invoke()
            self.failed_counts = {}
            self.last_counts = {'decision_rows':len(self.pending)}
            return self.pending
        except BaseException:
            self.failed_counts = {'discarded_trace_rows':len(self.pending)}
            raise
        finally:
            self.pending = self.position = None

    def record(self, frame, kind, **data):
        self.pending.append(dict(commit=self.number, ordinal=len(self.pending)+1,
                                 after_legacy_sequence=self.position(), site=site(frame),
                                 caller=site(frame.f_back), kind=kind, **freeze(data)))

    def active(self):
        return self.pending is not None and self.number==self.track['decision_command']

    def returned(self, code, offset, result):
        if not self.active():
            return
        frame = sys._getframe(1)
        d = frame.f_locals
        method = self.codes[code]
        if method == 'can_spend':
            if d['owner']==self.owner and d['state'].phase=='ai' and frame.f_back.f_globals.get('__name__')=='remake.strategic_ai':
                self.record(frame,method,checks=d['kind'],result=result,books=books(d['state'],self.owner))
            return
        if method == 'allied':
            if (d['first']==self.owner and frame.f_back.f_code is StrategicAI.attack_approaches.__code__):
                caller=frame.f_back.f_locals
                self.record(frame,method,source=caller['source'].id,target=caller['target'].id,
                            other=d['second'],result=result)
            return
        if method in ('actual_sortie_budget','actual_departure'):
            state=d['state']
            source=d.get('source') or d.get('city')
            if source.owner != self.owner:
                return
            data=dict(source=treasury(source),target=treasury(d['target']),accounts=books(state,self.owner),
                      officers=force(state,d['ids']), route=route(d['quote']))
            if method=='actual_sortie_budget':
                data.update(result=result, held=d['held'], available=d['available'], return_route=route(d['back']),
                            base_top_up=d.get('minimum'), optional_top_up=d.get('excess'))
            else:
                data.update(kind_sent=d['kind'], loaded=d['grain'], available_before=d['available'], unit=d['row']['id'])
            self.record(frame,method,**data)
            return
        ai = d['self']
        state = ai.state
        source = d.get('source') or d.get('city')
        target = d.get('target')
        owner = d.get('owner') or (source.owner if source is not None else None)
        if owner!=self.owner:
            return
        if method=='quote':
            if d['adjacent'] or {source.id,target.id} & self.watched_cities:
                self.record(frame,method,source=source.id,target=target.id,source_owner=source.owner,
                            target_owner=target.owner,mode=d['mode'],adjacent=d['adjacent'],result=route(result))
        elif method=='army':
            self.record(frame,method,source=treasury(source), target=target, transfer=d['transfer'],
                        available=force(state,d.get('available',())), guard_troops=d.get('need'),
                        guards=sorted(d.get('guards',()),key=str), result=force(state,result))
        elif method in ('provisioned','war_budget'):
            self.record(frame,method,source=treasury(source),route=route(d['quote']),
                        result=result, officers=force(state,d['ids']), checked_stock=d.get('stock'),
                        start_loaded=d.get('loaded'), held=d.get('held'))
        elif method=='attack_option':
            self.record(frame,method,source=treasury(source),target=treasury(target), books=books(state,owner),
                        tested=force(state,d['ids']), result=choices([result])[0] if result else None,
                        require_grain=d['require_grain'], joint=d.get('joint'))
        elif method=='attack_approaches':
            self.record(frame,method,approaches={k:[c.id for c in v] for k,v in result.items()},
                        reserved=sorted(d['reserved']), watched={key:treasury(state.cities[key])
                           for key in sorted(self.watched_cities)})
        elif method=='priority_targets':
            self.record(frame,method,all_targets=list(d['targets']), selected=sorted(result[0]), priority=result[1])
        elif method=='objective':
            self.record(frame,method,preferred=d['preferred'], actual=result[0], orders=choices(result[1]),
                        winners=[dict(target=r[2], score=-r[0], sources=r[3]) for r in d['winners']],
                        deferred=[dict(priority=r[0],target=r[1],decision=r[2]) for r in d['deferred']],
                        available_budget=d['available_budget'], books=books(state,owner))
        elif method=='plan':
            self.record(frame,method,chosen=result['target'], orders=choices(result['orders']),
                        books=books(state,owner), planned_turn=result['last_turn'])
        elif method in ('depart','reinforce'):
            self.record(frame,method,source=source.id, result=result, objective=d['plan']['target'],
                        orders=choices(d['plan']['orders']), books=books(state,owner))

    def executed(self, code, line):
        kind = self.lines[code].get(line)
        if kind is None or not self.active():
            return
        frame = sys._getframe(1)
        d = frame.f_locals
        state = d['self'].state
        city = d.get('city')
        if (d.get('owner') or (city.owner if city is not None else None)) != self.owner:
            return
        target = d.get('target')
        source = city.id if city is not None else None
        if code is StrategicAI.objective.__code__:
            self.record(frame,kind,target=target.id if target is not None else None,
                        targets=d['targets'], books=books(state,self.owner),
                        options=choices(d.get('options',[])) if target is not None else [],
                        sources=[o['source'] for o in d.get('members',[])],
                        **{k:d[k] for k in ('defend','limit','required','power','score','necessary','attack','prepare')
                           if k in d})
        elif code is StrategicAI.depart.__code__:
            self.record(frame,kind,source=source,target=d['order']['target'],order=choices([d['order']])[0],
                        books=books(state,self.owner),budget=d.get('budget'), usable=bool(d.get('usable')))
        else:
            self.record(frame,kind,source=source,target=target.id, mode=d.get('mode'),
                        officers=force(state,d.get('selected',d['ids'])),
                        min_attack=d['self'].settings['min_attack_troops'], joint=d['joint'],
                        reach=route(d.get('quote')), total=d.get('total'), strength=d.get('strength'))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    parser.add_argument('arm',choices=('N2-on','N3-on'))
    parser.add_argument('output',type=Path)
    parser.add_argument('--preflight',action='store_true')
    args=parser.parse_args()
    repo=Path.cwd()
    sys.path[:0]=[str(repo/'tools/economy-balance'),str(repo/'source')]
    global command_books,historical_campaigns,military_budget,StrategicAI,freeze
    from remake import command_books, historical_campaigns, military_budget
    from remake.strategic_ai import StrategicAI
    from v306_run import (PROTOCOL, ObservationAttempt, OriginalStream, Recorder, runtime, frozen,
                          HeadlessCampaign, Catalog, army_ration_budget, command_row, check, open_game,
                          read_json, sha, strategy, to_json, write_line, freeze)

    plan_path=args.archive.parent/'v3061/summary/checks/diagnosis-plan.json'
    history=args.archive.parent.parent
    pinned=subprocess.check_output(['git','-C',str(history),'show',FROZEN_AT+':'+PLAN_FILE])
    check(plan_path.read_bytes()==pinned,'The diagnosis plan differs from frozen Git content')
    plan=json.loads(pinned)
    track=next(x for x in plan['tracks'] if x['arm']==args.arm)
    actual=runtime()
    expected=dict(commit=plan['original_execution_commit'],source=plan['source_tree'],game=plan['game_tree'],**plan['runtime'])
    check(all(actual[k]==v for k,v in expected.items()), ('runtime identity',actual,expected))
    clean=subprocess.check_output(['git','status','--porcelain','--','source','game','tools/economy-balance'],text=True)
    check(not clean.strip(),'The original checkout must be clean')
    for member,digest in track['files'].items():
        check(sha(args.archive/member)==digest,('input hash',member))
    planned=sum(t['stop_after_call'] for t in plan['tracks'])
    check(planned==plan['planned_advances']==48 and plan['branch_commands']==0 and
          track['first_call']==1 and track['stop_after_call']==track['decision_command'], ('budget',track))
    original=args.archive/'raw'/args.arm
    original_manifest=read_json(original/'execution.json')
    protocol, receipt=frozen(PROTOCOL)
    check(receipt['sha256']==plan['validated_protocol_sha256'], ('protocol',receipt))
    case=protocol['cases'][args.arm.split('-')[0]]
    check(case==original_manifest['case'] and case['strategy']==track['strategy'] and case['seed']==track['seed']
          and original_manifest['enabled'] and original_manifest['complete']==72,('case identity',case))
    opened=monotonic()
    with strategy(track['strategy']):
        game=HeadlessCampaign(Catalog(repo/'game/data/campaigns'/f"{track['scenario']}.json"),record_journal=False)
        game.command('new',dict(protocol['configuration'],seed=case['seed'],
             route_safety_mode=protocol['arms'][case['arm']],**{army_ration_budget.FIELD: army_ration_budget.VERSION}),0)
        check(game.to_dict()==open_game(track['scenario'],original/'opening.save.json.gz').to_dict(),
              'Generated opening differs from authenticated original save')
        check(command_row(game,'new')==track['original_opening_receipt']==original_manifest['opening'],
              'Original opening receipt differs')
        trace=DecisionCapture(track,game)
        if args.preflight:
            print(args.arm, 'preflight passed with zero advancement calls')
            return
        args.output.mkdir(parents=True,exist_ok=False)
        manifest=dict(status='failed',arm=args.arm,input_files=track['files'],plan_commit=FROZEN_AT,
                      plan_sha256=sha256(pinned).hexdigest(),runtime=actual,advance_calls=0,complete=0,
                      actual_advances=0,game_commits=0,game_state_rollbacks=0,successful_evidence=0,
                      failures=0,retries=0,opening=track['original_opening_receipt'],commands=[])
        attempt=None
        try:
            with ExitStack() as stack:
                old=stack.enter_context(gzip.open(original/'events.jsonl.gz','rt',encoding='utf8'))
                diagnostic=stack.enter_context(gzip.open(args.output/'decision-events.jsonl.gz','wt',
                                                          encoding='utf8',compresslevel=6))
                compare=OriginalStream(old)
                record=Recorder(compare)
                stack.enter_context(record.installed())
                stack.enter_context(trace.installed())
                attempt=ObservationAttempt(record,trace)

                def commit(n,rows):
                    compare.finish()
                    actual=command_row(game,'observe_turn')
                    known=original_manifest['commands'][n-1]
                    check(all(actual[k]==known[k] for k in ('action','turn','rng','state')), ('world or RNG',n))
                    check(all(row['commit']==n for row in rows), ('wrong command trace',n))
                    if n==track['decision_command']:
                        check(rows and any(row['kind']=='attack_approaches' for row in rows),
                              ('decision node unobserved',n))
                    for row in rows:
                        write_line(diagnostic,row)
                    manifest['commands'].append(dict(index=n, **actual, ordered_events=compare.commands[n],
                                                        scoped_rows=len(rows)))
                    return actual

                for n in range(1,track['stop_after_call']+1):
                    manifest['advance_calls']+=1
                    attempt.command(game,'observe_turn',{},begin=compare.begin,commit=commit)
                    if n in (1,track['stop_after_call']) or n%10==0:
                        print(args.arm,n,'verified world, RNG and each historical event',flush=True)
                check(not record.audit.errors,record.audit.errors)
                manifest.update(status='complete',ordered_events=compare.events,
                    prefix_canonical_sha256=compare.stream_hash.hexdigest(),
                    prefix_original_bytes_sha256=compare.archive_hash.hexdigest(),
                    encoding_only_differences=compare.encoding_only_differences)
        except BaseException as error:
            manifest['failures']=1
            manifest.update(error=repr(error),failure=attempt.failure if attempt else None)
            raise
        finally:
            failure=attempt.failure if attempt else None
            completed=attempt.completed if attempt else 0
            committed=completed+int(bool(failure and failure['game_advanced']))
            failed_before_commit=int(bool(failure and not failure['game_advanced'] and
                failure['stage']=='game_and_legacy_output'))
            manifest.update(complete=completed,successful_evidence=completed,actual_advances=committed,
                            game_commits=committed,game_state_rollbacks=failed_before_commit,
                            elapsed_seconds=monotonic()-opened,
                            hooks_removed=sys.monitoring.get_tool(TOOL_ID) is None)
            path=args.output/'decision-events.jsonl.gz'
            if path.is_file():
                manifest['decision_events_sha256']=sha(path)
            to_json(args.output/'receipt.json',manifest)


if __name__=='__main__':
    main()

"""Capture V3051 on original archives using committed campaign transactions."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
import gzip
import json
from pathlib import Path
import resource
from time import monotonic
from unittest.mock import patch
from zipfile import ZipFile

from common import ROOT, TOOL_ROOT, Catalog, HeadlessCampaign, to_json
from remake import battle_placement, battle_reinforcements, command_books, domestic, grain_units
from remake import logistics, logistics_strategy, route_safety, strategic_ai, transport_capacity
from remake import transport_emergency as emergency, march_supply, winter_travel
from remake.campaign import digest
from remake.errors import GameError
from v305_observe import Recorder, cases, execute_case, identity, read, save, step, strategy
from v305_verify import check, normalized, sha, verify_run

PROTOCOL = TOOL_ROOT / 'docs/transport-safety-v3051/protocol.json'


def plan():
    return json.loads(PROTOCOL.read_bytes())


def unpack_reference(archive, output):
    for member_file in sorted((archive/'bundles').glob('*.manifest.json')):
        manifest=json.loads(member_file.read_bytes())
        source=archive/manifest['path']
        check(sha(source)==manifest['sha256'],source)
        with ZipFile(source) as zipped:
            check(set(zipped.namelist())==set(manifest['members']),source)
            for name, meta in manifest['members'].items():
                path=(output/name).resolve()
                check(path.is_relative_to(output.resolve()),name)
                if not path.exists():
                    path.parent.mkdir(parents=True,exist_ok=True)
                    path.write_bytes(zipped.read(name))
                check(path.stat().st_size==meta['bytes'] and sha(path)==meta['sha256'],path)


def load_opening(game,path,expected,version=None):
    check(sha(path)==expected,path)
    game.load_save(read(path),0)
    if version is not None:
        state=game.state
        pool=state.extension.get(route_safety.POOL)
        check(not pool or not any(pool[key] for key in ('episodes','missions','history')),
              'Only an empty laboratory opening may select a different experiment arm')
        route_safety.configure(state,version,state.extension[route_safety.MODE])
        game.validate(state)


def resolve_player(game,issue):
    """Normal player controls for unrelated pending combat in the archived tail."""
    for _ in range(300):
        state=game.state
        phase=state.phase
        if phase=='city':
            return
        if phase=='ai':
            issue('ai',{'turn':state.turn})
        elif phase=='arrivals':
            issue('arrivals',{})
        else:
            battle=state.battle
            payload=dict(battle_id=battle['id'])
            if phase=='result':
                issue('settle',payload)
            elif battle_reinforcements.supporting_side(battle):
                issue('battle_decline_support',payload)
            elif battle_placement.pending(battle):
                actor=battle_placement.view(game,state,battle)['actor']
                issue('battle_place',dict(payload,actor=actor,**battle['extended']['tactical']['positions'][str(actor)]))
            elif phase=='battle':
                issue('siege_withdraw' if battle['extended'].get('siege') else 'retreat',payload)
            else:
                raise ValueError(f'Cannot resolve player phase {phase}')
    raise ValueError('Player command limit reached')


def escort_gate(game,state,source,ident):
    city=state.cities[source]
    pool=logistics._pool(state)
    policy=pool['cities'][source]['policy']
    return dict(turn=state.turn,city=source,owner=city.owner,grain=city.grain,
        resources={field:getattr(city,field) for field in ('gold','grain','reserves')},
        minimum={field:policy['reserve_'+field] for field in ('gold','grain','reserves')},
        person=ident,rostered=ident in city.roster.officer_ids,active=ident in game._march_ids(state),
        staff=ident in domestic.officers_reserved_for_duty(state,city.owner),health=state.officers[ident].health,
        cooldown=pool['receipts'].get(str(ident)),city_cooldown=pool['receipts'].get('city:'+source),
        qualified=ident in logistics._eligible(game,state,city),
        slot=transport_capacity.dispatch_blocker(state,city),books=command_books.remaining(state,city.owner))


def escort_order(game,state,source,requested,ident):
    city=state.cities[source]
    policy=logistics._pool(state)['cities'][source]['policy']
    choices=[]
    if requested in state.cities and state.cities[requested].owner==city.owner:
        choices.append((0,0,requested))
    for raw in game._known_routes(state):
        if raw['mode']=='land' and source in (raw['from'],raw['to']):
            target=raw['to'] if raw['from']==source else raw['from']
            if target==requested or target not in state.cities or state.cities[target].owner!=city.owner:
                continue
            if quote:=logistics._safe_quote(game,state,city,state.cities[target],policy):
                choices.append((1,quote[1]['days'],target))
    for _,_,target in sorted(choices):
        outward=logistics._safe_quote(game,state,city,state.cities[target],policy)
        backward=logistics.convoy_return(game,state,city,state.cities[target],policy)
        if outward and backward:
            meals=logistics.escort_rations(game,state,[ident],outward[1],backward[1])
            if city.grain>=policy['reserve_grain']+meals+15:
                return dict(source=source,target=target,route_mode=outward[0],officers=[ident],
                            cargo=dict(grain=15,gold=0,reserves=0))
    raise ValueError('No real, funded destination for the same escort')


def grain_only_reuse(game,state,source,destination,ident):
    city=state.cities[source]
    target=state.cities[destination]
    check(city.owner==target.owner=='wu',('Grain reuse rights',source,destination))
    policies=logistics._pool(state)['cities']
    goal=policies[destination]['policy']['reserve_grain']
    need=logistics.supply_shortages(state,target,0,goal)[1]
    policy=policies[source]['policy']
    outward=logistics._safe_quote(game,state,city,target,policy)
    backward=logistics.convoy_return(game,state,city,target,policy)
    check(need>0 and outward and backward and policy['enabled'],(destination,need,outward,backward))
    prepaid=logistics.escort_rations(game,state,[ident],outward[1],backward[1])
    cargo=min(need,emergency.stock(game,state,city)-prepaid,policy['max_grain'])
    check(cargo>0 and 2*logistics.projected_grain(game,outward[1],cargo,state=state)>=prepaid,
          ('No affordable grain-only order',cargo,prepaid))
    return dict(source=source,target=destination,route_mode=outward[0],officers=[ident],
                cargo=dict(grain=cargo,gold=0,reserves=0)),prepaid,need


def continue_escort(game,issue,clock,kind,record,output,*,restore):
    def advance():
        if game.state.player=='observer':
            issue('observe_turn',{})
        else:
            resolve_player(game,issue)
            issue('end_turn',{})
            resolve_player(game,issue)

    task=game.state.extension[route_safety.POOL]['history'][0]
    ident=clock['officer']
    source=task['returned']['city']
    boundary=task['reusable_turn']
    check(boundary==clock['cooldown_turn'],(source,ident,boundary))
    if game.state.player!='observer':
        resolve_player(game,issue)
    while game.state.turn<boundary-1:
        advance()
    snapshots=[]
    returns=[]
    actual_ai=strategic_ai.run

    def quote():
        state=game.state
        with grain_units.using(state):
            return escort_gate(game,state,source,ident),escort_order(game,state,source,clock['target'],ident)

    if kind=='convoy':
        city=game.state.cities[source]
        current=logistics._pool(game.state)['cities'][source]['policy']['reserve_reserves']
        if city.reserves<current:
            issue('set_logistics',dict(city=source,policy=dict(reserve_reserves=0)))
    early,payload=quote()
    check(early['cooldown']==boundary and early['rostered'] and not early['active'] and not early['staff']
          and early['health']>0 and early['slot'] is None and early['books']>0 and not early['qualified'],early)
    if kind=='convoy':
        before=game.to_dict()
        revision=game.revision
        try:
            game.command('dispatch_transport',payload,revision)
        except GameError as error:
            rejection=str(error)
        else:
            raise AssertionError('Transport dispatch accepted before the receipt expired')
        check(before==game.to_dict() and revision==game.revision,'Rejected command affected state')
        snapshots.append(dict(stage='early_rejected',before=early,order=payload,error=rejection,unchanged=True))
        advance()
    else:
        def reject_at_ai(campaign,state,data):
            proposed,prepaid,need=grain_only_reuse(campaign,state,source,clock['target'],ident)
            before=digest(campaign.to_dict(state))
            try:
                logistics.dispatch(campaign,state,proposed,'wu',emergency_grain=prepaid)
            except GameError as error:
                rejection=str(error)
            else:
                raise AssertionError('AI dispatch accepted before the receipt expired')
            check(before==digest(campaign.to_dict(state)), 'Rejected AI choice affected state')
            snapshots.append(dict(stage='early_rejected',before=early,order=proposed,budget=prepaid,
                                  actual_deficit=need,error=rejection,unchanged=True))
            return actual_ai(campaign,state,data)
        with patch.object(strategic_ai,'run',reject_at_ai):
            advance()
    gate,chosen=quote()
    check(gate['cooldown'] is None and game.state.turn==boundary,gate)
    snapshots.append(dict(stage='expiry',before=gate,order=chosen))
    save(game,output/'release.save.json.gz')
    # Exercise ordinary and compact loading immediately before actor reuse in a
    # paired process. This checks the phase and transaction, not a synthetic actor.
    if restore:
        reopen(game)
    check(game.state.turn==boundary,'Restoration changed the release turn')
    if kind=='convoy':
        check(gate['qualified'],gate)
        expected=logistics._pool(game.state)['next_id']
        issue('dispatch_transport',chosen)
        returns.append(expected)
        if record is not None:
            record.focus=('convoy',expected,'wu')
    else:
        def dispatch_at_ai(campaign,state,data):
            gate=escort_gate(campaign,state,source,ident)
            if gate['qualified'] and gate['slot'] is None and gate['books']>0:
                origin=state.cities[source]
                payload,prepaid,need=grain_only_reuse(campaign,state,source,clock['target'],ident)
                before=(origin.grain,command_books.remaining(state,'wu'))
                row=logistics.dispatch(campaign,state,payload,'wu',emergency_grain=prepaid)
                check(row['source']==source and row['officers']==[ident],row)
                after=(origin.grain,command_books.remaining(state,'wu'))
                snapshots.append(dict(stage='new_ai_dispatch',before=gate,order=payload,actual_deficit=need,transport=row['id'],
                                      paid_grain=before[0]-after[0],paid_books=before[1]-after[1]))
                returns.append(row['id'])
                if record is not None:
                    record.focus=('convoy',row['id'],'wu')
            return actual_ai(campaign,state,data)
        for _ in range(4):
            with patch.object(strategic_ai,'run',dispatch_at_ai):
                advance()
            if returns:
                break
    check(len(returns)==1,'The frozen continuation did not reuse the same escort once')
    ident_convoy=returns[0]
    # At least one real day has to be charged. Another ordinary month/turn
    # cannot be substituted for an absent in-transit identity.
    if kind=='convoy':
        if restore:
            reopen(game)
        advance()
    if restore:
        reopen(game)
    if record is not None:
        record.write('escort_reuse_summary',dict(officer=ident,old_convoy=task['sender'],new_convoy=ident_convoy,
            source=source,mode='public_player' if kind=='convoy' else 'controlled_ai_choice',choices=snapshots))
    return dict(officer=ident,old_convoy=task['sender'],new_convoy=ident_convoy,source=source,choices=snapshots)


def reopen(game):
    before=game.to_dict()
    restored=HeadlessCampaign(game.catalog,record_journal=False)
    restored.load_save(game.export_save(compact=True),0)
    check(before==restored.to_dict(),'Save/load at live escort boundary changed the domain or RNG')
    game.load_save(restored.export_save(),game.revision)
    check(before==game.to_dict(),'Ordinary save/load changed the live domain or RNG')


def branch_replay(spec, variant):
    """Override at most one live decision, never commit a partial turn as a save."""
    native=route_safety._escape
    evidence=[]
    def choose(game,state,row,review=None,**keywords):
        here,option=native(game,state,row,review,**keywords)
        if not keywords.get('automatic') or row['id']!=spec['id'] or row['owner']!=spec['owner'] or (
                emergency.tick_now(state)!=spec['tick']):
            return here,option
        actual=march_supply.current_city(row['journeys'][-1])
        evidence.append(dict(state_sha256=digest(game.to_dict(state)),rng=game.to_dict(state)['rng'],
            turn=state.turn,tick=spec['tick'],unit=row['id'],officers=list(row['officers']),
            position=actual,selected=option.target if option else here,original=row['original_target'],
            cargo=dict(row['cargo']),bag=emergency.book(row)['remaining'],
            city_stock={city:state.cities[city].grain for city in {actual,row['source'],row['original_target']}},
            actual_route=row['journeys'][-1]['quote']['path']))
        check(len(evidence)==1,'Repeated frozen decision hook')
        if variant=='force_local':
            check(emergency.can_receive(game,state,row,state.cities[actual]),'Local forced branch no longer legal')
            return actual,None
        if variant=='force_home':
            alternatives=review.options(row,actual,[row['source']])
            alternatives=[candidate for candidate in alternatives if candidate.budget.total<=emergency.available(row)
                          and emergency.can_receive(game,state,row,state.cities[candidate.target])]
            check(alternatives,'Frozen counterpart no longer a lawful affordable return')
            return actual,min(alternatives,key=emergency.option_rank)
        return here,option
    return patch.object(route_safety,'_escape',choose),evidence


def special(task):
    output,reference,case,source,measured=task
    folder=output/case['id']
    folder.mkdir(parents=True,exist_ok=False)
    game=HeadlessCampaign(Catalog(ROOT/'game/data/campaigns'/f"{case['scenario']}.json"),record_journal=False)
    start_time=monotonic()
    timestamps=[]
    trace=None
    with strategy(case['strategy']), ExitStack() as stack:
        load_opening(game,reference/case['input'],case['input_sha256'],case.get('road_rules'))
        start=game.state.turn
        opening=game.to_dict()
        save(game,folder/'opening.save.json.gz')
        record=None
        if measured:
            stream=stack.enter_context(gzip.open(folder/'events.jsonl.gz','wt',compresslevel=3,encoding='utf-8'))
            record=Recorder(stream,tuple(case['focus']) if case.get('focus') else None)
            stack.enter_context(record.installed())
        def issue(action,payload):
            result=(record.command(game,action,payload) if record is not None else
                    game.command(action,payload,game.revision))
            snapshot=game.to_dict()
            timestamps.append(dict(action=action,payload=payload,turn=game.state.turn,state=digest(snapshot),
                                   rng=snapshot['rng'],result=digest(result)))
            return result
        if case.get('entry'):
            special_hook,trace=branch_replay(case['entry'],case['variant'])
            stack.enter_context(special_hook)
            for _ in range(case['turns']):
                step(game,issue)
            check(len(trace)==1,case['id'])
            to_json(folder/'decision.json',trace[0])
        else:
            kind=case['focus'][0]
            settings=plan()['controlled'][kind]
            if case.get('full_chain'):
                if kind=='convoy':
                    with grain_units.using(game.state):
                        offer=route_safety.view(game,game.state,'wu')['options'][0]
                    issue(route_safety.ORDER,route_safety._inputs(offer))
                for _ in range(4):
                    if game.state.extension[route_safety.POOL]['history']:
                        break
                    step(game,issue)
                history=game.state.extension[route_safety.POOL]['history']
                check(history,case['id'])
                save(game,folder/'first-receipt.save.json.gz')
            to_json(folder/'reuse.json',continue_escort(game,issue,settings,kind,record,folder,
                                                       restore=not case.get('continuous')))
        to_json(folder/'command-hashes.json',timestamps)
        state=game.to_dict()
        save(game,folder/'terminal.save.json.gz')
        if record is not None:
            record.armies.write(folder,game.state)
            check(not record.audit.errors,record.audit.errors)
    result=dict(case=case,source=source,measured=measured,completed_turns=state['turn']-start,outcome='complete',
                opening=normalized(opening),closing=normalized(state),rng=state['rng'],
                cpu_turns=[],flush_wall=0,wall_including_evidence=monotonic()-start_time,
                peak_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2),
                sha256={item.name:sha(item) for item in sorted(folder.iterdir()) if item.is_file()})
    to_json(folder/'identity.json',result)
    if measured:
        verify_run(output,result)
    print(case['id'],result['completed_turns'],flush=True)
    return result


def case_plan(phase,reference,history):
    frozen=plan()
    if phase in ('matrix','fixed','history','preflight'):
        rows=cases(phase,history)
        if phase=='matrix':
            rows=[row for row in rows if row['group']!='B0']
        return [dict(row,road_rules=3051) for row in rows]
    if phase=='entry':
        rows=[]
        for spec in frozen['entries']:
            scenario,ai=spec['scenario'],spec['ai']
            prefix=f'B1-{scenario}-2026-{ai}'
            for variant in ('ordinary','force_local' if scenario=='263-05' else 'force_home'):
                rows.append(dict(id=f'{prefix}-{variant}',group='B1',scenario=scenario,strategy=ai,seed=2026,
                    road_rules=3051,start=1,turns=spec['tick']//10+frozen['actions']['followup_turns'],
                    input=f'raw/matrix/{prefix}/opening.save.json.gz',input_sha256=spec['sha256'],
                    entry=spec,variant=variant,focus=['convoy',spec['id'],spec['owner']]))
        return rows
    return [dict(id=f'{phase}-{kind}',group='B2',scenario='208-10',strategy=211,seed=2026,
                 focus=[kind,1,'wu'],full_chain=phase!='old-tail',
                 input=f"raw/controlled/controlled-{kind}/{'terminal' if phase=='old-tail' else 'opening'}.save.json.gz",
                 input_sha256=spec['terminal' if phase=='old-tail' else 'opening'],
                 **({} if phase=='old-tail' else {'road_rules':3051}))
            for kind,spec in ((name,frozen['controlled'][name]) for name in ('convoy','march'))]


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=('unpack','matrix','history','fixed','preflight','entry','old-tail','new-tail'))
    parser.add_argument('--reference',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--historical-archive',type=Path)
    parser.add_argument('--no-observer',action='store_true')
    parser.add_argument('--continuous',action='store_true')
    parser.add_argument('--workers',type=int,default=1,choices=range(1,5))
    args=parser.parse_args()
    if args.phase=='unpack':
        unpack_reference(args.reference,args.output)
        return
    source=identity()
    rows=case_plan(args.phase,args.reference,args.historical_archive)
    if args.continuous:
        rows=[dict(row,continuous=True) for row in rows]
    args.output.mkdir(parents=True,exist_ok=True)
    to_json(args.output/'plan.json',dict(phase=args.phase,source=source,cases=rows))
    measured=not args.no_observer
    legacy=args.phase in ('matrix','fixed','history','preflight')
    if legacy:
        tasks=[(args.output,row,source,measured) for row in rows]
        worker=execute_case
    else:
        tasks=[(args.output,args.reference,row,source,measured) for row in rows]
        worker=special
    if args.workers==1:
        completed=[worker(task) for task in tasks]
    else:
        with ProcessPoolExecutor(args.workers) as pool:
            completed=list(pool.map(worker,tasks))
    to_json(args.output/'completed.json',completed)


if __name__=='__main__':
    main()

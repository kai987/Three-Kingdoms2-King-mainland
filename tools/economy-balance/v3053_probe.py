"""Replay one frozen live refuge decision or supplement the stable B0 trace."""
import argparse
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import subprocess
from time import monotonic, process_time
from unittest.mock import patch

from common import TOOL_ROOT, to_json
from remake import historical_campaigns, route_safety, transport_emergency as emergency, winter_travel
from remake.campaign import digest
from v305_observe import Recorder, identity, save, strategy
from v305_verify import check, read_json, read_save, sha
from v3052_probe import command_row, frozen, open_game

PLAN = TOOL_ROOT / 'docs/transport-safety-v3053/diagnostic-plan.json'


def original(raw, plan, name):
    entry=plan['input'][name]
    folder=raw/entry['directory']
    for fname,expected in entry['files'].items():
        check(sha(folder/fname)==expected,folder/fname)
    return folder


def eligible_choice(game,state,row,closest,options):
    """The exploratory rear-refuge hypothesis, evaluated on actual quotes."""
    if (closest is None or closest.quote.risk or row['delivery_done'] or not row['cargo']['grain']
            or closest.budget.total<=emergency.book(row)['remaining']):
        return closest,{}
    pressure={}
    for raw in game._known_routes(state):
        if raw['mode']!='land' or raw['from'] not in state.cities or raw['to'] not in state.cities:
            continue
        for here,there in ((raw['from'],raw['to']),(raw['to'],raw['from'])):
            owner=state.cities[there].owner
            if owner not in ('neutral',row['owner']) and not historical_campaigns.allied(state,row['owner'],owner):
                pressure.setdefault(here,set()).add(there)
    lead=closest.quote.route['routes']
    horizon=closest.quote.days+emergency.REVIEW_DAYS
    threats=route_safety._return_threats(state,row['owner'])
    eligible=[option for option in options if len(pressure.get(option.target,()))<len(pressure.get(closest.target,()))
        and option.quote.days<=horizon and option.quote.route['routes'][:len(lead)]==lead
        and option.budget.total<=emergency.available(row)
        and not route_safety._return_threatened(state,option,threats)
        and not winter_travel.seasonal_forecast(game,state,option.quote.route)['reaches']]
    choice=min(eligible,key=lambda option:(len(pressure.get(option.target,())),emergency.option_rank(option)),
               default=closest)
    return choice,{target:sorted(pressure.get(target,())) for target in sorted({o.target for o in options})}


def trial_hook(spec,variant,out):
    escape=route_safety._escape
    captured=[]
    invoked=False

    def select(game,state,row,review=None,**kw):
        nonlocal invoked
        if (not kw.get('automatic') or (row['id'],row['owner'],row['source'],emergency.tick_now(state))!=
                (spec['id'],spec['owner'],spec['source'],spec['tick'])):
            return escape(game,state,row,review,**kw)
        check(not invoked,'Repeated frozen entry')
        invoked=True
        normal_options=emergency.Review.options

        def capture(review, convoy, origin, receiving):
            options=normal_options(review,convoy,origin,receiving)
            if convoy is row:
                captured.append((origin,tuple(receiving),options))
            return options

        with patch.object(emergency.Review,'options',capture):
            here,choice=escape(game,state,row,review,**kw)
        check(here==spec['position'] and row['officers']==spec['officers'] and choice and choice.target=='xiapi'
              and len(captured)==1 and captured[0][0]==here,'Frozen live decision identity or shape changed')
        _,receivers,options=captured[0]
        available=emergency.available(row)
        funded=[option for option in options if option.budget.total<=available]
        rear,pressure=eligible_choice(game,state,row,choice,funded)
        other=choice if variant=='ordinary' else next((x for x in sorted(funded,key=emergency.option_rank)
                         if x.target==variant and x.quote.route['routes'][:len(choice.quote.route['routes'])]==
                            choice.quote.route['routes']),None)
        check(other is not None and other.target in receivers and
              emergency.can_receive(game,state,row,state.cities[other.target]) and
              not route_safety._return_threatened(state,other,route_safety._return_threats(state,row['owner']))
              and not winter_travel.seasonal_forecast(game,state,other.quote.route)['reaches'],variant)
        snapshot=game.to_dict(state)
        with gzip.open(out/'decision-state.json.gz','wt',encoding='utf-8',compresslevel=3) as stream:
            json.dump(dict(kind='in_command_read_only_snapshot',state=snapshot),
                      stream,ensure_ascii=False,separators=(',',':'))
        quotes=[route_safety._exit_evidence(o,None if o in funded else 'rations')
                for o in sorted(options,key=emergency.option_rank)]
        to_json(out/'decision.json',dict(variant=variant,tick=spec['tick'],state_hash=digest(snapshot),rng=snapshot['rng'],
            convoy=spec,carried=dict(bag=emergency.book(row)['remaining'],cargo=row['cargo']),
            evaluated=len(options),saved=len(quotes),funded=len(funded),receivers=len(receivers),
            actual_options=quotes,ordinary=choice.target,chosen=other.target,
            hypothesis_destination=rear.target,adjacent_hostile_land=pressure))
        return here,other

    return patch.object(route_safety,'_escape',select)


def run(raw,out,phase,variant):
    plan,protocol=frozen(PLAN)
    runtime=identity()
    check(runtime['host']['backend']==plan['case']['backend'],runtime['host'])
    native=TOOL_ROOT/'build/march-core/libmarch_core.dylib'
    check(sha(native)==plan['native_library_sha256'],native)
    before=monotonic()
    started=datetime.now(timezone.utc).isoformat()
    out.mkdir(parents=True,exist_ok=False)
    with strategy(plan['case']['strategy']):
        golden=original(raw,plan,'stable_B0' if phase=='supplement' else 'v3052_B1')
        commands=read_json(golden/'command-hashes.json')
        if phase=='supplement':
            game=open_game(plan['case']['scenario'],golden/'opening.save.json.gz')
            opening=golden/'opening.save.json.gz'
            first=0
            last=plan['supplement']['window']
            recorded=[x['action'] for x in commands]
            from contextlib import nullcontext
            runner=nullcontext()
        else:
            checkpoint=original(raw,plan,'boundary')
            opening=checkpoint/'opening.save.json.gz'
            game=open_game(plan['case']['scenario'],opening)
            first=plan['window']['decision_command']-1
            last=plan['window']['post_command_number']
            proof=read_json(checkpoint/'result.json')
            check(proof['prefix']==commands[:first],checkpoint)
            check(command_row(game,'observe_turn')==commands[first-1],checkpoint)
            runner=trial_hook(plan['entry_budget']['entry_identity'],variant,out)
            recorded=[x['action'] for x in commands[first:last]]
        save(game,out/'opening.save.json.gz')
        trace=[]
        with runner, gzip.open(out/'events.jsonl.gz','wt',encoding='utf-8',compresslevel=3) as stream:
            record=Recorder(stream)
            with record.installed():
                for index,action in enumerate(recorded,first):
                    check(action=='observe_turn',action)
                    cpu,wall=process_time(),monotonic()
                    record.command(game,action,{})
                    actual=command_row(game,action)
                    if phase=='supplement' or variant=='ordinary':
                        check(actual==commands[index],('exact archived trajectory divergence',index,actual,commands[index]))
                    trace.append(dict(actual,cpu_seconds=process_time()-cpu,wall_seconds=monotonic()-wall))
            check(not record.audit.errors,record.audit.errors)
        save(game,out/'terminal.save.json.gz')
        to_json(out/'command-hashes.json',trace)
        if phase=='trials':
            check((out/'decision.json').is_file(),'Decision entry was never executed')
            check(len(trace)==1+plan['window']['then_committed_turns'],trace)
        ending=game.to_dict()
        evidence=dict(schema='tk2-v3053-diagnostic-run-v1',phase=phase,variant=variant,
            pid=os.getpid(),start_utc=started,source=runtime,protocol=protocol,
            source_tree=subprocess.check_output(['git','rev-parse','HEAD:source'],cwd=TOOL_ROOT,text=True).strip(),
            frozen_opening_sha256=sha(opening),catalogue=read_save(out/'opening.save.json.gz')[2],
            exact_checked_commands=len(trace) if phase=='supplement' or variant=='ordinary' else first,
            verified_original_prefix_commands=first,
            closing=dict(turn=ending['turn'],state=digest(ending),rng=ending['rng']),
            used_commands=len(trace),elapsed_wall=monotonic()-before,
            files={name.name:sha(name) for name in sorted(out.iterdir()) if name.is_file()})
        to_json(out/'execution.json',evidence)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=('trials','supplement'))
    parser.add_argument('raw',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--variant',choices=('ordinary','pengcheng','donghai'),default='ordinary')
    args=parser.parse_args()
    run(args.raw,args.out,args.phase,args.variant)

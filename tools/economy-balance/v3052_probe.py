"""Replay the preregistered V3052 decisions at real committed boundaries."""
from argparse import ArgumentParser
from contextlib import ExitStack
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import subprocess
from time import monotonic, process_time
from unittest.mock import patch

from common import Catalog, HeadlessCampaign, ROOT, TOOL_ROOT, to_json
from remake import march_supply, route_safety, transport_emergency as emergency
from remake.campaign import digest
from v305_observe import Recorder, identity, read, save, step, strategy
from v305_verify import check, sha

DOCS=TOOL_ROOT/'docs/transport-safety-v3052'
PLAN=DOCS/'diagnostic-plan.json'


def frozen(path):
    relative=str(path.relative_to(TOOL_ROOT))
    blob=subprocess.check_output(['git','rev-parse',f'HEAD:{relative}'],cwd=TOOL_ROOT,text=True).strip()
    actual=subprocess.check_output(['git','hash-object',relative],cwd=TOOL_ROOT,text=True).strip()
    check(blob==actual, f'Experiment protocol is not committed: {relative}')
    return json.loads(path.read_bytes()), dict(sha256=sha(path),blob=blob,
        commit=subprocess.check_output(['git','log','-1','--format=%H','--',relative],cwd=TOOL_ROOT,text=True).strip())


def open_game(scenario,path):
    game=HeadlessCampaign(Catalog(ROOT/'game/data/campaigns'/f'{scenario}.json'),record_journal=False)
    game.load_save(read(path),0)
    return game


def command_row(game,action):
    doc=game.to_dict()
    return dict(action=action,turn=game.state.turn,state=digest(doc),rng=doc['rng'])


def archived(reference,plan,entry):
    case=reference/'v3051'/'raw'/'matrix'/entry['arm']
    expected=next(x for x in plan['source_inputs'] if x['archive']=='v3051' and x['case']==entry['arm'])
    check(sha(case/'identity.json')==expected['identity_sha256'],case)
    for name,value in expected.items():
        if name not in ('archive','case','identity_sha256'):
            check(sha(case/name)==value, f'Archived input differs: {case/name}')
    return case,json.loads((case/'command-hashes.json').read_bytes())


def prefix(reference,output,plan,entry,protocol):
    case,commands=archived(reference,plan,entry)
    output.mkdir(parents=True,exist_ok=False)
    with strategy(entry['strategy']):
        game=open_game('208-10',case/'opening.save.json.gz')
        before_turn=entry['tick']//10
        verified=[]
        while game.state.turn<before_turn:
            game.command('observe_turn',{},game.revision)
            evidence=command_row(game,'observe_turn')
            check(evidence==commands[len(verified)],f'V3051 command prefix diverged at turn {game.state.turn}')
            verified.append(evidence)
        save(game,output/'checkpoint.save.json.gz')
    to_json(output/'prefix.json',dict(plan=protocol,input=sha(case/'opening.save.json.gz'),
        checkpoint=sha(output/'checkpoint.save.json.gz'),commands=verified))


def selection(entry,variant,decisions):
    ordinary=route_safety._escape

    def choose(game,state,row,review=None,**kwargs):
        here, option=ordinary(game,state,row,review,**kwargs)
        if not kwargs.get('automatic') or (row['id'],row['owner'],row['source'],emergency.tick_now(state))!=(
                entry['id'],entry['owner'],entry['source'],entry['tick']):
            return here,option
        check(not decisions and here==entry['position'],'Wrong or repeated frozen entry')
        snapshot=game.to_dict(state)
        review=review or emergency.Review(game,state)
        book=emergency.book(row)
        details=dict(variant=variant,state_sha256=digest(snapshot),rng=snapshot['rng'],tick=entry['tick'],
            owner=row['owner'],officers=list(row['officers']),unit=row['id'],source=row['source'],
            position=march_supply.current_city(row['journeys'][-1]),cargo=dict(row['cargo']),
            bag=book['remaining'],source_route=row['journeys'][-1]['quote']['path'],
            stock={ident:state.cities[ident].grain for ident in sorted({here,row['source'],row['original_target']})},
            ordinary=route_safety._exit_evidence(option,None) if option else dict(city=here))
        if variant=='local_candidate_once':
            check(option is not None and emergency.can_receive(game,state,row,state.cities[here]),
                  'Frozen local alternative lost legal reception')
            details['home_projected_net']=route_safety._return_cargo(game,state,row,option)
            details['automatic_candidate_selects_local']=not route_safety._economical_custody(game,state,row,option)
            option=None
        elif variant=='home_candidate_once':
            check(option is not None and not emergency.can_receive(game,state,row,state.cities[here]),
                  'Frozen foreign entry is no longer an evacuation')
            choices=[candidate for candidate in review.options(row,here,[row['source']])
                if candidate.budget.total<=emergency.available(row)
                and emergency.can_receive(game,state,row,state.cities[candidate.target])]
            check(choices,'No lawful funded home action')
            checked={}
            preferred=route_safety._funded_home(game,state,row,option,choices,checked)
            option=min(choices,key=emergency.option_rank)
            details['automatic_candidate_city']=preferred.target
            details['automatic_candidate_checks']=checked
            details['home_projected_net']=route_safety._return_cargo(game,state,row,option)
        details['selected']=route_safety._exit_evidence(option,None) if option else dict(city=here)
        decisions.append(details)
        return here,option

    return patch.object(route_safety,'_escape',choose)


def branch(reference,checkpoint,output,plan,entry,variant,protocol):
    case,expected=archived(reference,plan,entry)
    before=json.loads((checkpoint/'prefix.json').read_bytes())
    opening=checkpoint/'checkpoint.save.json.gz'
    check(before['plan']==protocol and before['checkpoint']==sha(opening)
          and before['input']==sha(case/'opening.save.json.gz'),checkpoint)
    with strategy(entry['strategy']):
        game=open_game('208-10',opening)
        check(command_row(game,'observe_turn')==before['commands'][-1],checkpoint)
        output.mkdir(parents=True,exist_ok=False)
        decisions=[]
        commands=[]
        with gzip.open(output/'events.jsonl.gz','wt',compresslevel=3,encoding='utf-8') as stream, ExitStack() as stack:
            record=Recorder(stream)
            stack.enter_context(record.installed())
            stack.enter_context(selection(entry,variant,decisions))
            def issue(action,payload):
                record.command(game,action,payload)
                command=command_row(game,action)
                if variant=='ordinary':
                    check(command==expected[len(before['commands'])+len(commands)],command)
                commands.append(command)
            for _ in range(plan['window']['followup_command_count']+1):
                if game.state.phase=='finished':
                    break
                step(game,issue)
            check(len(decisions)==1 and not record.audit.errors,(entry,len(decisions),record.audit.errors))
        save(game,output/'terminal.save.json.gz')
        to_json(output/'decision.json', decisions[0])
        to_json(output/'command-hashes.json',commands)
        to_json(output/'identity.json',dict(status='exploratory',source=identity(),plan=protocol,
            prefix_sha256=sha(checkpoint/'prefix.json'),checkpoint_sha256=sha(opening),entry=entry,
            variant=variant,commands=len(commands),sha256={p.name:sha(p) for p in sorted(output.iterdir())}))


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=('prefix','branch'))
    parser.add_argument('strategy',type=int,choices=(211,212))
    parser.add_argument('--reference',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--checkpoint',type=Path)
    parser.add_argument('--variant')
    args=parser.parse_args()
    plan,protocol=frozen(PLAN)
    entry=next(e for e in plan['entries'] if e['strategy']==args.strategy)
    if args.phase=='prefix':
        prefix(args.reference,args.output,plan,entry,protocol)
    else:
        check(args.checkpoint and args.variant in entry['variants'],'Unknown bounded branch')
        branch(args.reference,args.checkpoint,args.output,plan,entry,args.variant,protocol)


if __name__=='__main__':
    main()

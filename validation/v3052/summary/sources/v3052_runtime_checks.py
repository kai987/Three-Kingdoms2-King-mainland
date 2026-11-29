"""Verify natural automatic decisions and real save/load boundaries."""
from argparse import ArgumentParser
from contextlib import ExitStack
import gzip
from pathlib import Path

from common import to_json
from remake import route_safety
from remake.campaign import digest
from v305_observe import Recorder, identity, prepare, save, strategy
from v305_verify import check, events, read_json, sha
from v3052_probe import DOCS, command_row, frozen, open_game


def run(job,output,reference):
    source=identity()
    plan,protocol=frozen(DOCS/'protocol.json')
    result=dict(job=job,identity=source,protocol=protocol)
    if job=='off':
        refs=reference/'v305'/'raw'/'matrix'
        exact=[]
        for case in plan['matrix']:
            if case['group']!='B0':
                continue
            before=refs/case['id']
            meta=next(k for k in plan['matrix_references']['v305'] if k==case['id'])
            keep=plan['matrix_references']['v305'][meta]
            check(sha(before/'command-hashes.json')==keep['commands_sha256'],before)
            with strategy(case['strategy']):
                game,_=prepare(case)
                observed=[]
                for _ in range(3):
                    game.command('observe_turn',{},game.revision)
                    observed.append(command_row(game,'observe_turn'))
                check(observed==read_json(before/'command-hashes.json')[:3],case)
            exact.append(dict(case=case['id'],rules=0,old_checks=keep,commands=observed))
        result['cases']=exact
        to_json(output,result)
        return

    specs={
        'badong':('208-10',211,460,34,'liu_zhang','badong','receive_here'),
        'guangling-211':('208-10',211,120,2,'wei','xiapi','start_return'),
        'guangling-212':('208-10',212,70,2,'wei','henan',None),
        'jiameng':('263-05',211,50,3,'shu','fuling','start_return'),
    }
    scenario,ai,tick,ident,owner,dest,action=specs[job]
    case=dict(group='B1',road_rules=3052,scenario=scenario,seed=2026,strategy=ai)
    output.mkdir(parents=True,exist_ok=False)
    with strategy(ai):
        game,_=prepare(case)
        prefix=[]
        while game.state.turn<tick//10:
            game.command('observe_turn',{},game.revision)
            prefix.append(command_row(game,'observe_turn'))
        save(game,output/'opening.save.json.gz')
        clone=open_game(scenario,output/'opening.save.json.gz')
        check(clone.to_dict()==game.to_dict(),job)
        observed=[]
        ordinary=[]
        with gzip.open(output/'events.jsonl.gz','wt',compresslevel=3,encoding='utf-8') as stream, ExitStack() as stack:
            rec=Recorder(stream,('convoy',ident,owner))
            stack.enter_context(rec.installed())
            for _ in range(3):
                rec.command(game,'observe_turn',{})
                observed.append(command_row(game,'observe_turn'))
            check(not rec.audit.errors,rec.audit.errors)
        for _ in range(3):
            # Ordinary envelope at the post-choice boundary as well as the compact opening.
            clone.load_save(clone.export_save(),clone.revision)
            clone.command('observe_turn',{},clone.revision)
            ordinary.append(command_row(clone,'observe_turn'))
        check(observed==ordinary,('Observer/save parity',job))
    decisions=[row for row in events(output/'events.jsonl.gz') if row['kind']=='road_safety_decision'
        and (row['unit_id'],row['tick'],row['owner'])==(ident,tick,owner)]
    check(len(decisions)==1,('Missing exact live choice',job,decisions))
    row=decisions[0]
    check(row['executed'] and row['receiving_city']==dest and (action is None or row['action']==action),row)
    save(game,output/'terminal.save.json.gz')
    result.update(prefix=prefix,decision=row,commands=observed,save_parity=True,observer_parity=True,
                  files={p.name:sha(p) for p in output.iterdir()})
    to_json(output/'result.json',result)


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('job',choices=('off','badong','guangling-211','guangling-212','jiameng'))
    parser.add_argument('output',type=Path)
    parser.add_argument('reference',type=Path)
    args=parser.parse_args()
    run(args.job,args.output,args.reference)


if __name__=='__main__':
    main()

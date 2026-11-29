"""Verify cross-backend live boundaries and observer rollback from real commands."""
from argparse import ArgumentParser
import gzip
from hashlib import sha256
from pathlib import Path

from common import to_json
from remake import grain_units, route_safety
from remake.errors import GameError
from v305_observe import Recorder, identity, strategy
from v305_verify import check, events, read_json, sha
from v3052_probe import command_row, open_game


def cross(root):
    output={}
    ai={'badong':211,'guangling-211':211,'guangling-212':212,'jiameng':211}
    for name,policy in ai.items():
        folder=root/'boundaries'/name
        saved=folder/'opening.save.json.gz'
        expected=read_json(folder/'result.json')
        check(sha(saved)==expected['files'][saved.name],saved)
        rows=[]
        with strategy(policy):
            game=open_game('263-05' if name=='jiameng' else '208-10',saved)
            for _ in range(3):
                game.load_save(game.export_save(compact=True),game.revision)
                game.command('observe_turn',{},game.revision)
                rows.append(command_row(game,'observe_turn'))
        check(rows==expected['commands'],name)
        output[name]=dict(backend='python',full_state_rng_and_commands_equal=True,rows=rows,input_sha256=sha(saved))
    return output


def rollback(root):
    opening=root/'custody-rust'/'new-tail-convoy'/'opening.save.json.gz'
    output=root/'boundaries'/'rollback.events.jsonl.gz'
    game=open_game('208-10',opening)
    with grain_units.using(game.state):
        offer=route_safety.view(game,game.state,'wu')['options'][0]
    payload=route_safety._inputs(offer)
    with gzip.open(output,'wt',compresslevel=3,encoding='utf-8') as f:
        recorder=Recorder(f)
        with recorder.installed():
            recorder.command(game,route_safety.ORDER,payload)
            before=game.to_dict()
            sequence=recorder.sequence
            rev=game.revision
            try:
                recorder.command(game,route_safety.ORDER,payload)
            except GameError as error:
                explanation=str(error)
            else:
                raise ValueError('Repeated dispatch was accepted')
            check(game.to_dict()==before and game.revision==rev and recorder.sequence==sequence and
                  recorder.pending is None and not recorder.audit.errors,'Rollback leaked domain or observation')
    committed=list(events(output))
    check(sum(row['kind']=='issued_command' for row in committed)==
          sum(row['kind']=='committed_command' for row in committed)==
          sum(row['kind']=='road_order' for row in committed)==1,'Rollback leaked action receipt')
    return dict(input_sha256=sha(opening),events_sha256=sha(output),error=explanation,accepted_orders=1,
                failed_receipts=0,domain_and_rng_unchanged=True)


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    args=parser.parse_args()
    to_json(args.root/'boundaries'/'cross-backend-and-rollback.json',
            dict(source=identity(),bounds=cross(args.root),rollback=rollback(args.root)))


if __name__=='__main__':
    main()

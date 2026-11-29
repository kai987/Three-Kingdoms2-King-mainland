"""Verify the current engine against short exact legacy replays and an active new observer."""
from argparse import ArgumentParser
from pathlib import Path
import gzip

from remake import route_safety
from v3051_verify import save
from v3052_probe import command_row, open_game
from v305_observe import Recorder, identity, strategy
from v305_verify import check, events, read_json, read_save, sha

CASE = '208-10-2026-211'


def legacy(raw):
    inputs = {
        0:raw/'references/v305/raw/matrix'/('B0-'+CASE),
        305:raw/'references/v305/raw/matrix'/('B1-'+CASE),
        3051:raw/'references/v3051/raw/matrix'/('B1-'+CASE),
        3052:raw/'matrix'/('B1-'+CASE),
    }
    records={}
    for version,folder in inputs.items():
        opening=folder/'opening.save.json.gz'
        old=read_json(folder/'command-hashes.json')
        # Replay far enough to include the real Guangling reroute/dock. For
        # 3052 include the originally observed Badong receipt as well.
        window=47 if version==3052 else 16
        with strategy(211):
            game=open_game('208-10',opening)
            check(game.state.extension.get(route_safety.FIELD,0)==version,(folder,version))
            compared=[]
            for expected in old[:window]:
                game.command('observe_turn',{},game.revision)
                actual=command_row(game,'observe_turn')
                check(actual==expected,(version,game.state.turn,actual,expected))
                compared.append(actual)
        records[version]=dict(opening_sha256=sha(opening),historical_commands_sha256=sha(folder/'command-hashes.json'),
                              complete_commands=window,compared=compared)
    return records


def observer(raw, output):
    opening=raw/'boundaries/guangling-211/opening.save.json.gz'
    results={}
    for observed in (False,True):
        with strategy(211):
            game=open_game('208-10',opening)
            pool=game.state.extension[route_safety.POOL]
            check(not any(pool[tag] for tag in ('episodes','missions','history')),'active historical duties')
            game.state.extension[route_safety.FIELD]=3053
            game.validate(game.state)
            trail=output/'observer-3053-native-events.jsonl.gz'
            reports=[]
            if observed:
                with gzip.open(trail,'wt',encoding='utf-8',compresslevel=3) as stream:
                    record=Recorder(stream)
                    with record.installed():
                        for _ in range(3):
                            record.command(game,'observe_turn',{})
                            reports.append(command_row(game,'observe_turn'))
                    check(not record.audit.errors,record.audit.errors)
            else:
                for _ in range(3):
                    game.command('observe_turn',{},game.revision)
                    reports.append(command_row(game,'observe_turn'))
            results[observed]=reports
    check(results[False]==results[True],'the observer changed full state or RNG')
    matches=[]
    for row in events(trail):
        if (row['kind']=='road_safety_decision' and row['unit_kind']=='convoy' and row['unit_id']==2
                and row['tick']==120):
            matches.append(row)
    check(len(matches)==1 and matches[0]['reason']=='funded_rear_refuge'
          and matches[0]['receiving_city']=='pengcheng',matches)
    packed=read_save(opening)
    return dict(input_sha256=sha(opening),input_catalogue=packed[2],trace_sha256=sha(trail),
                real_decision=matches[0],with_and_without_observer=results[True])


def main():
    cli=ArgumentParser(description=__doc__)
    cli.add_argument('historical',type=Path)
    cli.add_argument('output',type=Path)
    args=cli.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    save(args.output/'native-version-guard.json',dict(source=identity(),
         old=legacy(args.historical),observer=observer(args.historical,args.output)))


if __name__=='__main__':
    main()

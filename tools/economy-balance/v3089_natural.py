"""Run a registered original opening and reconcile posted meals and duplicate supply."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

from common import TOOL_ROOT, to_json
from v3081_analysis import PROTOCOL as prior, summarize
from v3081_observe import Recorder
from remake.campaign import digest
from contextlib import ExitStack
import gzip
from v3085_campaign import opened
from v308_pairs import write

SPEC=json.loads((TOOL_ROOT/'docs/monsoon-grain-v3089/protocol.json').read_text())


def execute(output,index,candidate=False):
    case=SPEC['holdouts'][index]
    replay_opening(output, case, candidate)


def replay_opening(output, case, candidate=False, *, extra_rules=None):
    game=opened(case['scenario'],case['seed'])
    if candidate:
        from v3081_observe import engine
        from remake import monsoon_cargo
        game=engine(case['scenario'])
        rules=json.loads((TOOL_ROOT/'docs/personnel-competition-v3075/opening.json').read_text())
        game.command('new',dict(rules,seed=case['seed'],monsoon_cargo_rules_version=monsoon_cargo.VERSION, **(extra_rules or {})),0)
        assert game.state.extension[monsoon_cargo.FIELD]==monsoon_cargo.VERSION
    directory=output/f"{case['scenario']}-{case['seed']}"
    directory.mkdir(parents=True,exist_ok=False)
    saved=game.export_save(compact=True)
    write(directory/'opening.json.gz',saved)
    folder=directory/'observation'
    folder.mkdir()
    recorder=Recorder()
    with ExitStack() as stack:
        recorder.install(stack)
        stream=stack.enter_context(gzip.open(folder/'events.jsonl.gz','wt',encoding='utf8',compresslevel=2))
        for _ in range(case['turns']):
            with recorder.audit.command(game,'observe_turn'):
                game.command('observe_turn',{},game.revision)
            world=game.to_dict()
            state=game.state
            recorder.append('run','turn',dict(turn=state.turn,year=state.year,month=state.month,day=state.day,
                world=digest(world),rng=world['rng'],battles=state.battle_counter))
            recorder.flush(stream)
            if state.phase=='finished':break
    assert not recorder.audit.errors
    write(folder/'terminal.json.gz',game.export_save(compact=True))
    write(folder/'run.json',dict(case,opening_checksum=saved['checksum'],turns=state.turn-1,
        version=3043,catalog_sha256=game.catalog.sha256,audit=recorder.audit.metrics()))
    with patch.dict(prior,turn_limit=case['turns']):
        costs,overlaps,_,_,_=summarize(directory/'observation')
    to_json(directory/'costs.json',dict(costs))
    to_json(directory/'overlaps.json',overlaps)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('index',type=int,choices=range(len(SPEC['holdouts'])))
    parser.add_argument('--candidate',action='store_true')
    args=parser.parse_args()
    execute(args.output,args.index,args.candidate)

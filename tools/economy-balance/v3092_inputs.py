"""Bind actual turn-start checkpoints to the V3.0.9.1 source replay."""
import argparse
import hashlib
from contextlib import ExitStack
from pathlib import Path

from common import ROOT, to_json
from remake.campaign import digest
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v309_observe import Ledger
from v3091_advance_buy import install as advance_buy

SPEC = read(ROOT / 'docs/return-first-leg-v3092/protocol.json')


def authentic(archive, path):
    manifest = dict(line.split('  ', 1)[::-1] for line in (archive/'SHA256SUMS').read_text().splitlines())
    file = archive/path
    assert hashlib.sha256(file.read_bytes()).hexdigest() == manifest[path]
    return read(file)


def prefix(archive, out, case):
    root = f"raw/holdouts/{case['scenario']}-{case['seed']}/"
    game = engine(case['scenario'])
    opening = authentic(archive, root+'opening.json.gz')
    game.load_save(opening, 0)
    advance = case['lane']=='advance'
    path = root+('advance/advance' if advance else 'observed')+'-turns.json.gz'
    ref = authentic(archive,path)
    ledger = Ledger()
    receipts, worlds = [], []
    with ExitStack() as hooks:
        if advance:
            ledger.install(hooks)
            advance_buy(hooks,game,ledger,receipts)
        while game.state.turn < case['checkpoint']:
            game.command('observe_turn',{},game.revision)
            ledger.rows.clear()
            state = game.to_dict()
            expected=ref[game.state.turn-2]
            assert (expected['turn'],expected['world'],expected['rng'])==(game.state.turn,digest(state),state['rng'])
            worlds.append([game.state.turn,expected['world'],expected['rng']])
    if advance:
        original=authentic(archive,root+'advance/summary.json')['intervention']
        assert len(original)==len(receipts)==1
        keys = [k for k in receipts[0] if digest(receipts[0][k]) != digest(original[0][k])]
        assert not keys, [(k,receipts[0][k],original[0][k]) for k in keys]
    folder=out/case['name']
    folder.mkdir(parents=True,exist_ok=True)
    write(folder/'checkpoint.json.gz',game.export_save(compact=True))
    last=case['end']+1
    to_json(folder/'prefix.json',dict(case=case,archive=SPEC['archive'],reference=path,worlds=worlds,
        replay=[{k:r[k] for k in ('turn','world','rng')} for r in ref if case['checkpoint']<r['turn']<=last],
        checkpoint_sha256=hashlib.sha256((folder/'checkpoint.json.gz').read_bytes()).hexdigest()))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('case',choices=[x['name'] for x in SPEC['cases']])
    a=p.parse_args()
    prefix(a.archive,a.out,next(x for x in SPEC['cases'] if x['name']==a.case))

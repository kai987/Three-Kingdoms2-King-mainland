"""Recover the incident from the public V3085 checkpoint, checking each committed state."""
import argparse
from pathlib import Path

from common import to_json
from remake.campaign import digest
from v3081_observe import engine
from v3085_results import lines
from v3086_replay import source
from v308_pairs import write


def recover(archive, out, *, comparison=False):
    case='227-02-850501' if comparison else '227-02-850502'
    stage='screen' if comparison else 'long'
    anchor, first, end=(104,114,119) if comparison else (360,407,411)
    game=engine('227-02')
    save=source(archive,stage,case,anchor)
    game.load_save(save,0)
    turns={r['step']:r for r in lines(archive/'raw'/stage/case/'turns.jsonl.gz') if anchor<=r['step']<=end}
    out.mkdir(parents=True,exist_ok=False)
    checked=[]
    for step in range(anchor,end+1):
        if step>anchor:
            game.command('observe_turn',{},game.revision)
        world=game.to_dict()
        h=digest(world)
        assert (h,world['rng'])==(turns[step]['world'],turns[step]['rng']),step
        checked.append(dict(step=step,world=h,rng=world['rng']))
        if step>=first:
            write(out/f'turn-{step}.json.gz',game.export_save(compact=True))
    to_json(out/'recovery.json',dict(case=case,stage=stage,anchor=anchor,anchor_checksum=save['checksum'],matched=checked))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path);parser.add_argument('output',type=Path)
    parser.add_argument('--comparison',action='store_true')
    args=parser.parse_args()
    recover(args.archive,args.output,comparison=args.comparison)

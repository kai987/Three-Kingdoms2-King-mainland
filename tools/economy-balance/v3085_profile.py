"""Profile one real turn, verifying its domain against the natural campaign."""
import argparse
import cProfile
import gzip
import json
from pathlib import Path
import pstats

from common import to_json
from remake.campaign import digest
from v3081_observe import engine
from v3085_results import lines


def profile(directory, step, output):
    scenario = json.loads((directory/'run.json').read_text())['scenario']
    game = engine(scenario)
    closest = max(file for file in directory.glob('turn-*.json.gz') if int(file.name[5:8])<step)
    save = json.loads(gzip.decompress(closest.read_bytes()))
    game.load_save(save,0)
    for _ in range(save['state']['turn'],step):
        game.command('observe_turn',{},game.revision)
    expected = next(r for r in lines(directory/'turns.jsonl.gz') if r['step']==step)
    profiler = cProfile.Profile()
    with profiler:
        game.command('observe_turn',{},game.revision)
    assert digest(game.to_dict())==expected['world']
    data=pstats.Stats(profiler).strip_dirs()
    rows=[dict(file=file,line=line,function=fn,primitive_calls=cc,calls=nc,own_s=tt,total_s=ct)
          for (file,line,fn),(cc,nc,tt,ct,_) in data.stats.items()]
    to_json(output,dict(case=directory.name,step=step,checkpoint=closest.name,
                        world=expected['world'],by_total=sorted(rows,key=lambda r:-r['total_s'])[:60],
                        by_own=sorted(rows,key=lambda r:-r['own_s'])[:40]))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('step',type=int)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    profile(args.directory,args.step,args.output)

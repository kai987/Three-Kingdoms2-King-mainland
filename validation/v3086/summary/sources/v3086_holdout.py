"""Independent natural campaign; pair both engines at the registered cutoff."""
import argparse
import gzip
import json
from pathlib import Path
from common import to_json
from remake import transport_capacity
from remake.campaign import digest
from v3085_campaign import opened, encoded
from v3086_replay import PROTOCOL
from v308_pairs import write


def run(directory, control, supplement=False):
    rule=PROTOCOL['supplement' if supplement else 'independent']
    game=opened(rule['scenario'],rule['seed'])
    dest=directory/('control' if control else 'release')
    dest.mkdir(parents=True,exist_ok=False)
    write(dest/'opening.json.gz',game.export_save(compact=True))
    maximum=rule.get('maximum',720)
    cutoff=maximum
    found=None
    steps=0
    marker=directory/'cutoff.json'
    with gzip.open(dest/'turns.jsonl.gz','wt',encoding='utf8',compresslevel=3) as stream:
        while steps<cutoff and game.state.phase!='finished':
            if control and marker.exists():
                cutoff=json.loads(marker.read_text())['limit']
                if steps>=cutoff:break
            before=game.export_save(compact=True) if not control and found is None else None
            moves=[]
            def capture(kind,row):
                if kind in ('departure','delivery','terminal'):
                    moves.append(dict(event=kind,**row))
            with transport_capacity.observing(capture):
                game.command('observe_turn',{},game.revision)
            steps+=1
            world=game.to_dict()
            closed=[m for m in moves if m.get('outcome')=='empty_closed']
            stream.write(encoded(dict(step=steps,world=digest(world),rng=world['rng'],moves=moves,
                                active=[r['id'] for r in game.state.extension['logistics']['convoys']]))+'\n')
            if closed and found is None and not control:
                found=steps
                write(dest/'before-first.json.gz',before)
                write(dest/'after-first.json.gz',game.export_save(compact=True))
                cutoff=max(rule['turns'],min(maximum,found+3))
                tmp=directory/'cutoff.tmp'
                to_json(tmp,dict(limit=cutoff,first=found))
                tmp.replace(marker)
            if steps%60==0:print(steps,flush=True)
    if not control and found is None:
        to_json(marker,dict(limit=steps,first=None))
    write(dest/'end.json.gz',game.export_save(compact=True))
    to_json(dest/'run.json',dict(seed=rule['seed'],scenario=rule['scenario'],steps=steps,
                                 first_empty=found,phase=game.state.phase))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path);parser.add_argument('--control',action='store_true')
    parser.add_argument('--supplement',action='store_true')
    opts=parser.parse_args();run(opts.output,opts.control,opts.supplement)

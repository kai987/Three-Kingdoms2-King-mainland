"""Make public observer inputs with native full-state, receipt and RNG expectations."""
import argparse
from pathlib import Path

from common import to_json
from remake import monsoon_followup
from remake.campaign import digest
from v3081_observe import engine
from v3086_results import read
from v3087_results import movement
from v308_pairs import write
from v30810_cases import SHU, CHIBI, CASES


def make(root, previous, out):
    samples = []
    def fixture(name, scenario, source, ident, start, count, enabled=False):
        game = engine(scenario)
        game.load_save(read(source),0)
        if enabled:
            monsoon_followup.configure(game.state,30810)
        while game.state.turn < start:
            game.command('observe_turn',{},game.revision)
        assert game.state.turn == start
        folder = out/name
        folder.mkdir(parents=True,exist_ok=True)
        write(folder/'before.json.gz',game.export_save(compact=True))
        assert movement(game.to_dict(),ident)[0] is not None
        result = dict(after=[], movement=[], rng=[], worlds=[], checksums=[], posted=[])
        for _ in range(count):
            game.command('observe_turn',{},game.revision)
            world = game.to_dict()
            active, trip = movement(world,ident)
            result['after'].append(active)
            result['movement'].append(trip)
            result['rng'].append(world['rng'])
            result['worlds'].append(digest(world))
            result['checksums'].append(game.export_save()['checksum'])
        to_json(folder/'result.json',result)
        to_json(folder/'browser.json',dict(checksum=result['checksums'][0]))
        samples.append([name,ident,count])
    common = root/'checkpoints'/CHIBI/'candidate/before-113.json.gz'
    for label, enabled in [('3089', False), ('30810', True)]:
        fixture('fufeng-'+label,'208-10',common,201,113,1,enabled)
        fixture('wuling-'+label,'208-10',common,221,120,1,enabled)
    for ident, prior in [(264,259),(265,255),(338,333),(373,370),(394,391),(452,432)]:
        _,city,start,_ = CASES[ident]
        fixture(f'{city}-{ident}','227-02',root/'checkpoints'/SHU/'candidate'/f'before-{start}.json.gz',
                prior,start,1,True)
    fixture('xuantu-260','227-02',previous/'raw/fixtures/original-126.json.gz',260,127,3)
    fixture('xuantu-followup','227-02',previous/'raw/fixtures/candidate-126.json.gz',260,127,3,True)
    to_json(out/'samples.json',samples)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('root','previous','out'):
        p.add_argument(arg,type=Path)
    a=p.parse_args()
    make(a.root,a.previous,a.out)

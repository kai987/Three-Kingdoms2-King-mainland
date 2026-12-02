"""Reproduce all fixed branches from archived openings or the V3088 Xuantu checkpoint."""
import argparse
from pathlib import Path

import common  # Make the selected runtime available before importing campaign modules.
from remake import monsoon_cargo
from remake.campaign import verified_save_content
from v3081_observe import engine
from v3086_results import read
from v3089_fixed import authentic
from v30810_replay import reference, replay
from v308_pairs import write

SHU = '227-02-890901'
CHIBI = '208-10-890902'
CASES = {
    264: (SHU, 'wenshan', 124, 133), 265: (SHU, 'fuling', 124, 132),
    338: (SHU, 'leping', 141, 149), 373: (SHU, 'guangwei', 148, 156),
    394: (SHU, 'leping', 153, 161), 452: (SHU, 'liaodong', 167, 175),
    210: (CHIBI, 'fufeng', 113, 131), 231: (CHIBI, 'wuling', 119, 123),
    261: ('227-02-870701', 'xuantu', 126, 134),
}


def enable(scenario, saved, output):
    game = engine(scenario)
    game.load_save(saved,0)
    monsoon_cargo.configure(game.state,monsoon_cargo.VERSION)
    game.validate(game.state)
    write(output, game.export_save(compact=True))


def run_case(archive, previous, root, ident, modes):
    case, city, start, end = CASES[ident]
    fixed = root / 'fixed'
    fixed.mkdir(exist_ok=True, parents=True)
    if ident == 261:
        save = root / 'xuantu-before-126.json.gz'
        enable('227-02', authentic(previous,'turn-125.json.gz'), save)
        expected, lane = None, 'xuantu'
    else:
        save = root / 'checkpoints' / case / 'candidate' / f'before-{start}.json.gz'
        expected = reference(archive / 'raw/paired/candidate' / case / 'observation')
        lane = 'candidate'
    for mode in modes:
        out = fixed / f'{ident}-{lane}-{mode}.json.gz'
        replay(save, out, city, ident, start, end, mode, expected)


def wuling(archive, root):
    case = root / 'checkpoints' / CHIBI
    before = case / 'release/before-113.json.gz'
    same = root / 'wuling-enabled.json.gz'
    enable('208-10', read(before), same)
    assert verified_save_content(read(same)) == verified_save_content(read(case/'candidate/before-113.json.gz'))
    for lane, source in (('release',before), ('candidate',same)):
        expected = reference(archive / 'raw/paired' / lane / CHIBI / 'observation')
        replay(source,root/'fixed'/f'0-{lane}-normal.json.gz','wuling',0,113,123,'normal',expected)
    replay(same,root/'fixed/0-candidate-followup.json.gz','wuling',0,113,123,'followup')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('previous', type=Path)
    parser.add_argument('root', type=Path)
    parser.add_argument('id', type=int, choices=[0,*CASES])
    parser.add_argument('modes', nargs='*', default=['normal','local','wait','route','followup'])
    args=parser.parse_args()
    if args.id:
        run_case(args.archive,args.previous,args.root,args.id,args.modes)
    else:
        wuling(args.archive,args.root)

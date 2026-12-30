"""Run the pre-registered independent five-year comparisons and reconcile actual food books."""
import argparse
from pathlib import Path

from common import TOOL_ROOT
from v3086_results import read
from v3089_natural import replay_opening
from v3089_books import verify


def run(out, index, lane):
    spec = read(TOOL_ROOT / 'docs/grain-followup-v30810/protocol.json')
    case = spec['holdouts'][index]
    folder = out / 'paired' / lane
    name = f"{case['scenario']}-{case['seed']}"
    replay_opening(folder, case, candidate=lane != 'official',
                   extra_rules={'monsoon_followup_rules_version': 30810} if lane == 'followup' else None)
    verify(folder / name, out / 'books' / lane / name)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('index',type=int,choices=(0,1))
    p.add_argument('lane',choices=('official','monsoon','followup'))
    args = p.parse_args()
    run(args.output,args.index,args.lane)

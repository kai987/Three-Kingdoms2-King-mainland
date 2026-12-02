"""Run a preregistered V3088 natural comparison with the standard receipt observer."""
import argparse
from pathlib import Path

from v3087_observe import observe, transparent
from v3088_inputs import PROTOCOL


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('index',type=int,choices=range(len(PROTOCOL['holdouts'])))
    parser.add_argument('--verify-unobserved',type=Path)
    args=parser.parse_args()
    case=PROTOCOL['holdouts'][args.index]
    name=f"{case['scenario']}-{case['seed']}"
    dest=args.output/name
    if args.verify_unobserved:
        transparent(case,dest,args.verify_unobserved/name)
    else:
        observe(case,dest)

"""Run the registered new-seed reference pairs with the V3.0.8.1 collector."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path

from common import ROOT
from remake.march_core import backend_status
from v3081_observe import pair

PROTOCOL = json.loads((ROOT / 'docs/wharf-scheduling-v3082/protocol.json').read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--analyze-to', type=Path, help='Recompute results from completed pairs')
    args = parser.parse_args()
    if args.analyze_to:
        from v3081_analysis import analyze, PROTOCOL as previous
        matrix = PROTOCOL['holdout']
        protocol = dict(previous, holdout_seeds=matrix['seeds'], scenarios=matrix['scenarios'],
                        versions=matrix['reference_versions'])
        analyze(args.output.parent, args.analyze_to, ['holdout'], protocol=protocol)
        return
    if os.environ.get('PYTHONHASHSEED') != '0' or backend_status()['engine'] != 'rust':
        parser.error('Set PYTHONHASHSEED=0 and MARCH_CORE_BACKEND=rust')
    matrix = PROTOCOL['holdout']
    jobs = [(scenario, seed, args.output) for seed in matrix['seeds'] for scenario in matrix['scenarios']]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for label in pool.map(pair, jobs):
            print(label, flush=True)


if __name__ == '__main__':
    main()

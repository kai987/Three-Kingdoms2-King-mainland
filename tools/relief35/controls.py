"""Independent full game controls for decisions unaffected by the grain correction."""
import gzip
import json
from pathlib import Path
import subprocess
import sys

from replay import shortage

SAMPLES = (('210-11', 20810), ('234-02', 18402), ('184-02', 18402), ('190-01', 18402))


def compare(root, generate=False):
    for case, seed in SAMPLES:
        path = Path('budget')/str(seed)/'24'/f'{case}.json.gz'
        with gzip.open(root/'raw'/path) as f:
            first = json.load(f)
        assert not shortage(first)
        replay = root/'controls'/path
        if generate and not replay.exists():
            subprocess.check_call([sys.executable, '-B', 'tools/trade34/run.py', 'one',
                                   str(root/'controls'), 'budget', case, str(seed)])
        with gzip.open(replay) as f:
            last = json.load(f)
        for d in (first, last):
            assert d['status'] == 'complete' and len(d['rows']) == 181
            for row in d['rows']:
                row.pop('cpu')
        for i, (a,b) in enumerate(zip(first['rows'], last['rows'])):
            assert a == b, (case, seed, i, [k for k in a if a[k] != b[k]])
        assert first == last, (case, seed, first['save'], last['save'])
        print('Matched', case, seed, last['save'], flush=True)


if __name__ == '__main__':
    compare(Path(sys.argv[1]), '--run' in sys.argv)

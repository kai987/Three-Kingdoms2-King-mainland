"""Re-run the complete upper bound of the guard, irrespective of outcome."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import subprocess
import sys

plan = json.loads(Path('docs/verification/trade34/correction.json').read_text())
src, dst = map(Path, sys.argv[1:3])


def replay(path):
    with gzip.open(path) as f:
        d = json.load(f)
    if d['status'] != 'complete' or max(t['bill'].get('unpaid',0) for t in d['rows']) < plan['trigger']:
        return 0
    target = dst / path.relative_to(src)
    if target.exists():
        with gzip.open(target) as f:
            assert json.load(f)['status'] == 'complete'
        return 0
    return subprocess.call([sys.executable, '-B', 'tools/trade34/run.py', 'one',
                            dst, 'budget', d['case'], str(d['seed'])])


if __name__ == '__main__':
    with ThreadPoolExecutor(int(sys.argv[3])) as pool:
        sys.exit(int(any(list(pool.map(replay, sorted((src/'budget').rglob('*.gz')))))))

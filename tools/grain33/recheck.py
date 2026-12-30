"""Replay every treatment started before the last AI payroll safeguard."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import subprocess
import sys

from run import CASES, PLAN

folder = Path(sys.argv[1])
cases = [(c,s) for c in CASES for s in PLAN['seeds']][:25]
assert cases[-1] == ('208-10',18402)


def run_sample(job):
    case, seed = job
    output = folder/'retry'/'rotation'/str(seed)/str(PLAN['stage'])/(case+'.json.gz')
    if output.exists():
        check = json.loads(gzip.decompress(output.read_bytes()))
        assert check['status'] == 'complete'
        return 0
    return subprocess.call([sys.executable, '-B', 'tools/grain33/run.py', 'one',
                            str(folder/'retry'), 'rotation', case, str(seed)])


with ThreadPoolExecutor(int(sys.argv[2])) as pool:
    sys.exit(int(any(list(pool.map(run_sample, cases)))))

"""Priority-first order, same observer, rule flags and raw format as the control."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import gzip
import json
import runpy
import subprocess
import sys

plan = json.loads(Path('docs/verification/relief35/plan.json').read_text())
runner = 'tools/trade34/run.py'
cases = runpy.run_path(runner)['CASES']
order = plan['priority'] + [c for c in cases if c not in plan['priority']]
assert sorted(cases) == sorted(order)
folder, workers = sys.argv[1:3]


def launch(job):
    case, seed = job
    path = Path(folder)/'budget'/str(seed)/'24'/(case+'.json.gz')
    if path.exists():
        with gzip.open(path) as f:
            doc = json.load(f)
        if (doc['case'], doc['seed'], doc['status'], len(doc['rows'])) != (case, seed, 'complete', 181):
            raise RuntimeError(f'Keep incomplete sample before retry: {path}')
        return 0
    return subprocess.call([sys.executable, '-B', runner, 'one', folder, 'budget', case, str(seed)])


with ThreadPoolExecutor(int(workers)) as pool:
    jobs = [(c, s) for c in order for s in plan['seeds']]
    sys.exit(int(any(list(pool.map(launch, jobs)))))

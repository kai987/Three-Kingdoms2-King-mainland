"""Replay every actual grain shortfall, independent of scenario or outcome."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import runpy
import subprocess
import sys
import time


def shortage(doc):
    return sum(r['bill'].get('grain', 0) - r['bill'].get('grain_paid', 0) for r in doc['rows'])


def complete(path):
    if path.exists():
        try:
            doc = json.load(gzip.open(path))
        except (EOFError, OSError, ValueError):
            return None
        if doc['status'] == 'complete' and len(doc['rows']) == 181:
            return doc


if __name__ == '__main__':
    root, workers = Path(sys.argv[1]), int(sys.argv[2])
    runner = 'tools/trade34/run.py'
    script = runpy.run_path(runner)
    plan = json.loads(Path('docs/verification/relief35/plan.json').read_text())
    order = plan['priority'] + [c for c in script['CASES'] if c not in plan['priority']]
    pending = [(c, s) for c in order for s in plan['seeds']]
    def replay(case, seed):
        return subprocess.call([sys.executable, '-B', runner, 'one', str(root/'settled'),
                                'budget', case, str(seed)])
    jobs = []
    with ThreadPoolExecutor(workers) as pool:
        while pending:
            for case, seed in list(pending):
                suffix = Path('budget')/str(seed)/'24'/(case+'.json.gz')
                doc = complete(root/'raw'/suffix)
                if not doc:
                    continue
                pending.remove((case, seed))
                if not shortage(doc):
                    continue
                if (root/'settled'/suffix).exists():
                    assert complete(root/'settled'/suffix)
                    continue
                jobs.append(pool.submit(replay, case, seed))
            if pending:
                if '--follow' not in sys.argv or (root/'stop-final').exists():
                    raise ValueError(f'Unpaired: {pending}')
                time.sleep(10)
        sys.exit(int(any([job.result() for job in jobs])))

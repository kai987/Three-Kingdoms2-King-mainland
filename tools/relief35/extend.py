"""Additional assessments for the emergency-stock rule. Never use these to select pilots."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import runpy
import subprocess
import sys
import time
from replay import complete, shortage

cases = runpy.run_path('tools/trade34/run.py')['CASES']
plan = json.loads(Path('docs/verification/relief35/plan.json').read_text())
cash = json.loads(Path('docs/verification/relief35/cash.json').read_text())


def affected(doc):
    return any(d[6] >= 100 and d[2] > 0 for row in doc['rows'] for d in row['deficits'].values())


def launch(job):
    case,seed=job
    return subprocess.call([sys.executable,'-B','tools/trade34/run.py','one',str(root/'extended'),
                            'budget',case,str(seed)])


if __name__=='__main__':
    root=Path(sys.argv[1])
    queue=[(c,s) for c in cases for s in plan['seeds'] if [c,s] not in cash['pilots']]
    jobs=[]
    with ThreadPoolExecutor(int(sys.argv[2])) as pool:
        while queue:
            for job in list(queue):
                case,seed=job
                path=Path('budget')/str(seed)/'24'/(case+'.json.gz')
                doc=complete(root/'raw'/path)
                if doc and shortage(doc):
                    doc=complete(root/'settled'/path)
                if not doc:
                    continue
                queue.remove(job)
                if not affected(doc):
                    continue
                if (root/'extended'/path).exists():
                    assert complete(root/'extended'/path)
                    continue
                jobs.append(pool.submit(launch, job))
            if queue:
                if '--follow' not in sys.argv or (root/'stop-extended').exists():
                    raise ValueError(queue)
                time.sleep(15)
        sys.exit(int(any([job.result() for job in jobs])))

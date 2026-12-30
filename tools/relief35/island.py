"""Retest all remaining grain deficits. The cash decision uses the previous panel."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import time
from replay import complete, shortage
from extend import cases, plan, cash, affected


def original(root, path, case, seed, extra):
    doc = complete(root/'raw'/path)
    if doc and shortage(doc):
        doc = complete(root/'settled'/path)
    if doc and extra and affected(doc):
        folder = 'liquidation' if [case,seed] in cash['pilots'] else 'extended'
        doc = complete(root/'retry'/folder/path) or complete(root/folder/path)
    return doc


if __name__=='__main__':
    root=Path(sys.argv[1])
    target=sys.argv[2]
    assert target in ('rear','rear-cash')
    queue=[(c,s) for c in cases for s in plan['seeds']]
    jobs=[]
    with ThreadPoolExecutor(int(sys.argv[3])) as pool:
        while queue:
            for case,seed in list(queue):
                path=Path('budget')/str(seed)/'24'/(case+'.json.gz')
                doc=original(root,path,case,seed,target=='rear-cash')
                if not doc:
                    continue
                queue.remove((case,seed))
                if not shortage(doc):
                    continue
                if (root/target/path).exists():
                    assert complete(root/target/path)
                    continue
                jobs.append(pool.submit(subprocess.call,[sys.executable,'-B','tools/trade34/run.py',
                    'one',str(root/target),'budget',case,str(seed)]))
            if queue:
                if '--follow' not in sys.argv or (root/'finish-island').exists():
                    raise ValueError(queue)
                time.sleep(12)
    sys.exit(int(any([job.result() for job in jobs])))

"""Replay every arrested cash proposal without overwriting the original receipt."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import subprocess
import sys
import time

def failed(root):
    for folder in ('liquidation','extended'):
        for path in sorted((root/folder).glob('budget/*/24/*.json.gz')):
            with gzip.open(path) as fh:
                data=json.load(fh)
            if data['status']=='error':
                assert 'Stale payroll quote' in data['reason'], data['reason']
                yield path.relative_to(root), data


if __name__=='__main__':
    root = Path(sys.argv[1])
    def repeat(args):
        rel,data = args
        return subprocess.call([sys.executable,'-B','tools/trade34/run.py','one',
            str(root/'retry'/rel.parts[0]),'budget',data['case'],str(data['seed'])])
    jobs = {}
    with ThreadPoolExecutor(int(sys.argv[2])) as pool:
        while True:
            stop = (root/'finish-retry').exists() or '--follow' not in sys.argv
            for rel,doc in failed(root):
                if rel not in jobs and not (root/'retry'/rel).exists():
                    jobs[rel]=pool.submit(repeat,(rel,doc))
            if stop:
                break
            time.sleep(15)
        sys.exit(int(any([job.result() for job in jobs.values()])))

"""Verify the execution lists in completed campaign unittest job logs against their module receipts."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

JOB = re.compile(r"verify / campaign-rules \((python|rust), ([1-6])\)")
CASE = re.compile(r"^\S+Z test\w* \((test_remake_[\w.]+)\)", re.M)


def collect(run_dir, log_dir):
    jobs = [j for page in json.loads((run_dir/'jobs.json').read_bytes()) for j in page['jobs']]
    url = json.loads((run_dir/'run.json').read_bytes())['repository']['full_name']
    log_dir.mkdir(parents=True, exist_ok=True)
    def read_job(job):
        backend, shard = JOB.fullmatch(job['name']).groups()
        if job['conclusion'] != 'success':
            raise ValueError('Incomplete test job')
        path = log_dir / f"{job['id']}.log"
        if not path.exists():
            content = subprocess.check_output(['gh','api',f"repos/{url}/actions/jobs/{job['id']}/logs"])
            path.write_bytes(content)
        log = path.read_text(encoding='utf-8-sig')
        cases = CASE.findall(log)
        declared = re.findall(r"Campaign shard \d+/6: (\d+) files, (\d+) cases", log)
        ran = re.findall(r"^\S+Z Ran (\d+) tests? in ", log, re.M)
        if len(declared) != 1 or ran != [str(len(cases))] or int(declared[0][1]) != len(cases):
            raise ValueError(f"Unaccounted unittest execution in {job['name']}: {len(cases)}, {declared}, {ran}")
        receipt = json.loads(next(run_dir.glob(f'campaign-timings-{backend}-{shard}-*/campaign-timings.json')).read_bytes())
        assigned = sorted(Path(f).stem for f in receipt['files'])
        actual_modules = sorted({c.split('.')[0] for c in cases})
        if assigned != actual_modules:
            raise ValueError(f"Module execution differs in {job['name']}")
        return backend, shard, cases
    result = {}
    selected = [j for j in jobs if JOB.fullmatch(j['name'])]
    if len(selected) != 12:
        raise ValueError('Expected twelve jobs')
    with ThreadPoolExecutor(max_workers=4) as pool:
        for backend, shard, cases in pool.map(read_job, selected):
            result.setdefault(backend, {})[shard] = cases
    return result


def counts(receipts):
    return {b:Counter(c for cases in rows.values() for c in cases) for b,rows in receipts.items()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_dir', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--compare', type=Path)
    args = parser.parse_args()
    receipts = collect(args.run_dir, args.run_dir/'case-logs')
    if args.compare and counts(receipts) != counts(json.loads(gzip.decompress(args.compare.read_bytes()))):
        raise ValueError('Observed test multiplicity changed between runs')
    args.output.write_bytes(gzip.compress(json.dumps(receipts,sort_keys=True).encode(),mtime=0))
    for b,c in counts(receipts).items():
        print(b, sum(c.values()), len(c), sha256(json.dumps(sorted(c.items())).encode()).hexdigest())

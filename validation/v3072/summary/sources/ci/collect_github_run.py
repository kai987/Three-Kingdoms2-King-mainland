"""Collect bounded validation artifacts and exact log evidence for one GitHub attempt."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import shutil
import subprocess
import time

from ci_scope import discover


def retry(arguments, cwd):
    for number in range(3):
        try:
            return subprocess.check_output(arguments, cwd=cwd)
        except subprocess.CalledProcessError:
            if number==2:
                raise
            time.sleep(2**number)


def collect(root, target, repository, run_id, head, attempt):
    root, target = root.resolve(), target.resolve()
    target.mkdir(parents=True,exist_ok=True)
    job_dir = target/'jobs'
    job_dir.mkdir(exist_ok=True)
    fields = 'databaseId,attempt,status,conclusion,event,headSha,headBranch,workflowName,url,createdAt,updatedAt,jobs'
    run = retry(['gh','run','view',str(run_id),'--repo',repository,'--json',fields],root)
    record = json.loads(run)
    assert (record['databaseId'],record['attempt'],record['headSha'],record['conclusion'])==(run_id,attempt,head,'success')
    (target/'github-run.json').write_bytes(run)
    scope=discover(root,head)
    (target/'expected-scope.json').write_text(json.dumps(scope,indent=2)+'\n')
    artifacts = retry(['gh','api',f'repos/{repository}/actions/runs/{run_id}/artifacts?per_page=100'],root)
    (target/'github-artifacts.json').write_bytes(artifacts)

    patterns = {
        'test-plan': f'test-plan-{head}',
        'verified': f'verified-candidate-{head}-attempt-{attempt}',
        'browser-summary': f'browser-timing-summary-{head}',
        'campaign-timings': f'campaign-timings-*-{head}-attempt-{attempt}',
        'soak': f'campaign-soak-execution-*-{head}-attempt-{attempt}',
        'soak-parity': f'campaign-soak-parity-{head}-attempt-{attempt}',
    }

    def download(item):
        directory,pattern = item
        selector = '--pattern' if '*' in pattern else '--name'
        retry(['gh','run','download',str(run_id),'--repo',repository,selector,pattern,
               '--dir',str(target/directory)],root)

    names = {'verify / native-rules','verify / source-and-browser','verify / web-build','verify / gate',
             'verify / resupply-ui','verify / campaign-soak'}

    def logs(job):
        ident = job['databaseId']
        path = job_dir/f'{ident}.log'
        content = retry(['gh','api',f'repos/{repository}/actions/jobs/{ident}/logs'],root)
        assert not content.startswith(b'PK'), f'Expected raw GitHub job log {ident}'
        path.write_bytes(content)
        return job['name'], path

    names.update(scope['matrix']['campaign-rules'])
    names.update(scope['matrix']['browser-ui'])
    requested = [job for job in record['jobs'] if job['name'] in names]
    assert {job['name'] for job in requested}==names
    assert all(job['conclusion']=='success' for job in requested)
    with ThreadPoolExecutor(max_workers=5) as clients:
        downloads = [clients.submit(download,item) for item in patterns.items()]
        records = dict(clients.map(logs,requested))
        for request in downloads:
            request.result()
    shutil.copyfile(records['verify / resupply-ui'],target/'resupply.log')
    node = retry(['git','ls-tree','-r','--name-only',head,'tests/'],root).decode()
    scripts = [file for file in node.splitlines() if re.fullmatch(r'tests/test_remake_[\w-]+\.cjs',file)]
    assert scripts
    (target/'node-test-files.txt').write_text('\n'.join(scripts)+'\n')

    step = 'Offline journey identity and transport decision evidence'
    interesting = re.compile(r'Ran \d+ tests?|test result: ok\.|Rust/WASM parity|Verified candidate|'
                             r'\{"ok":true,"pyodide":|\{"cross_host": true|\{"native":|##\[group\]Run for file in game')
    excerpts = []
    for name,path in records.items():
        offline = False
        for line in path.read_text().splitlines():
            if '##[group]Run' in line:
                offline = name=='verify / source-and-browser' and 'run_v3055_evidence_tests.py' in line
            if offline or interesting.search(line):
                excerpts.append(f'{name}\t{step if offline else ""}\t{line}')
    (target/'collected-job-excerpts.log').write_text('\n'.join(excerpts)+'\n',encoding='utf-8')


if __name__=='__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('developer',type=Path)
    p.add_argument('target',type=Path)
    p.add_argument('--repository',default='kai987/Three-Kingdoms2-King-mainland')
    p.add_argument('--run',required=True,type=int)
    p.add_argument('--head',required=True)
    p.add_argument('--attempt',required=True,type=int)
    a = p.parse_args()
    collect(a.developer,a.target,a.repository,a.run,a.head,a.attempt)

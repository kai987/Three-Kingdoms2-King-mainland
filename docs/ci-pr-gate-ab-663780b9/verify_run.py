"""Recompute A/B timings and coverage from one immutable GitHub Actions run.

From any checkout containing SHA: python3 verify.py RUN_ID SHA A|B OUTPUT_DIR
Requires gh with read access to the repository and its Actions logs/artifacts.
"""
from collections import Counter
from datetime import datetime
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from zipfile import ZipFile

run, sha, mode, target = sys.argv[1:]
assert mode in ('A', 'B')
out = Path(target)
out.mkdir(parents=True, exist_ok=True)
repo = 'kai987/Three-Kingdoms2-King-mainland'
gh = shutil.which('gh') or '/opt/homebrew/bin/gh'
def api(path):
    return subprocess.check_output([gh,'api',f'repos/{repo}/actions/{path}'])
def timestamp(value):
    return int(datetime.fromisoformat(value.replace('Z','+00:00')).timestamp())
def from_tree(path):
    return json.loads(subprocess.check_output(['git','show',f'{sha}:{path}']))
def digest(values):
    return sha256(json.dumps(sorted(values),ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

metadata = json.loads(api(f'runs/{run}'))
assert metadata['head_sha']==sha and metadata['event']=='workflow_dispatch'
assert metadata['conclusion']=='success' and metadata['run_attempt']==1
raw_jobs = json.loads(api(f'runs/{run}/jobs?per_page=100'))
assert raw_jobs['total_count']==len(raw_jobs['jobs'])
jobs = {j['name'].removeprefix('verify / '):j for j in raw_jobs['jobs']}
assert {name for name,j in jobs.items() if j['conclusion']!='success'}=={'docs-check','scoped-tests'}
assert all(jobs[k]['conclusion']=='skipped' for k in ('docs-check','scoped-tests'))
start=min(timestamp(j['started_at']) for j in jobs.values() if j['conclusion']=='success')
schedules={name:[timestamp(j['started_at'])-start,timestamp(j['completed_at'])-start]
           for name,j in jobs.items() if j['conclusion']=='success'}
raw_artifacts=json.loads(api(f'runs/{run}/artifacts?per_page=100'))
assert raw_artifacts['total_count']==len(raw_artifacts['artifacts'])
artifacts={a['name']:a for a in raw_artifacts['artifacts']}
hashes={}
def artifact(name, filename):
    a=artifacts[name]
    cached=out/f'{a["id"]}.zip'
    if not cached.exists():
        cached.write_bytes(api(f'artifacts/{a["id"]}/zip'))
    raw=cached.read_bytes()
    hashes[name]=sha256(raw).hexdigest()
    assert a['digest']=='sha256:'+hashes[name]
    with ZipFile(BytesIO(raw)) as z:
        return json.loads(z.read(filename))

plan=artifact(f'test-plan-{sha}','test-plan.json')
assert plan['head']==sha and plan['mode']=='full' and plan['full'] and not plan['publish']
assert all(plan[k] for k in ('native','rules','soak','resupply','web'))
registry=from_tree('tools/ci/test-groups.json')['modules']
registered_cases={row['id'] for row in from_tree('tools/browser-tests/cases.json')['cases']}
assert len(registry)==188 and len(registered_cases)==59
module_sets={b:[] for b in ('python','rust')}
suites={}
for backend, files in module_sets.items():
    for shard in range(1,7):
        name=f'campaign-rules ({backend}, {shard})'
        d=artifact(f'campaign-timings-{backend}-{shard}-{sha}-attempt-1','campaign-timings.json')
        assert (d['backend'],d['shard'],d['shards'],d['passed'])==(backend,shard,6,True)
        assert Counter(d['files'])==Counter(d['module_ms'].keys())
        assert all(v>0 for v in d['module_ms'].values())
        files.extend(d['files'])
        if mode=='A':
            assert 'workers' not in d
        else:
            assert [w['worker'] for w in d['workers']]==[1,2]
            assert all(w['files'] and w['elapsed_ms']>0 for w in d['workers'])
            assert Counter(f for w in d['workers'] for f in w['files'])==Counter(d['files'])
        ident=jobs[name]['id']
        cache=out/f'{ident}.log'
        if not cache.exists():
            cache.write_bytes(api(f'jobs/{ident}/logs'))
        log=cache.read_text(errors='replace')
        totals=re.findall(r'Z Ran (\d+) tests? in [\d.]+s\s*$',log,re.M)
        skips=re.findall(r'Z OK(?: \(skipped=(\d+)\))?\s*$',log,re.M)
        assert len(totals)==len(skips)==(1 if mode=='A' else 2), (name,totals,skips)
        ids=re.findall(r'Z (?:test_\w+|runTest) \(([^()\r\n]+)\)',log)
        count=sum(map(int,totals))
        assert len(ids)==count,(name,len(ids),count)
        skip_lines=re.findall(r"Z (.+\.\.\. skipped .+)$",log,re.M)
        assert len(skip_lines)==sum(int(v or 0) for v in skips)
        suites[name]=dict(count=count,skipped=sorted(skip_lines),test_ids_sha256=digest(ids),
                          files_sha256=digest(d['files']),log_sha256=sha256(cache.read_bytes()).hexdigest())
    assert Counter(files)==Counter(registry.keys())

browser=artifact(f'browser-timing-summary-{sha}','summary.json')
assert browser['commit']==sha and browser['executions']==118
for device in ('desktop-chromium','touch-chromium'):
    cases=[c for c in browser['cases'] if c['project']==device]
    assert Counter(c['id'] for c in cases)==Counter(registered_cases)
    assert all(len(c['attempts'])==1 and c['attempts'][0]['status']=='passed' for c in cases)
rules=[v for n,v in schedules.items() if n.startswith('campaign-rules')]
ui={n:v for n,v in schedules.items() if n.startswith('browser-ui')}
assert len(rules)==12 and len(ui)==6 and len(schedules)==34
last=max((end,name) for name,(_,end) in schedules.items() if name!='gate')
result=dict(run=int(run),sha=sha,mode=mode,gate_s=schedules['gate'][1],
    event_to_gate_s=start+schedules['gate'][1]-timestamp(metadata['created_at']),
    runner_s=sum(e-s for s,e in schedules.values()),campaign_runner_s=sum(e-s for s,e in rules),
    critical_job=last[1],jobs=schedules,suites=suites,modules={b:len(v) for b,v in module_sets.items()},
    browser_case_sha256=digest((c['project'],c['id']) for c in browser['cases']),
    browser_executions=browser['executions'],artifacts_sha256=hashes)
(out/f'result-{run}.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print({k:result[k] for k in ('run','mode','gate_s','event_to_gate_s','runner_s','campaign_runner_s','critical_job','modules','browser_executions')})

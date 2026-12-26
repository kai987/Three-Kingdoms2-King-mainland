"""Verify coverage and compare complete runs using the downloaded JSON receipts."""
from collections import Counter
from datetime import datetime
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parent
CONTROL = 51986724174
SCHEDULED = 52009260543


def seconds(start, end):
    def utc(text):
        return datetime.fromisoformat(text.replace('Z', '+00:00'))
    return int((utc(end)-utc(start)).total_seconds())


def elapsed(row):
    return seconds(row['started_at'], row['completed_at'])


def load(folder, name):
    return json.loads((folder / (name+'.json')).read_text())


def check(rid):
    folder = ROOT / str(rid)
    run = load(folder, 'jobs')
    assert run['id'] == int(rid) and run['event'] == ('schedule' if int(rid)==SCHEDULED else 'workflow_dispatch')
    assert run['run_attempt'] == 1 and run['conclusion'] == 'success'
    summary = load(folder, 'browser')
    assert summary['commit'] == run['head_sha']
    cases = Counter((r['project'], r['id'], r['title']) for r in summary['cases'])
    assert len(cases) == summary['executions'] == 172 and set(cases.values()) == {1}
    assert all([a['status'] for a in r['attempts']]==['passed'] for r in summary['cases'])
    modules, test_counts = {}, {}
    for backend in ('python','rust'):
        files = []
        for index in range(1,7):
            row = load(folder, f'{backend}-{index}')
            assert (row['backend'],row['shard']) == (backend,index) and row['passed']
            assert len(row['workers']) == 2 and all(w['passed'] for w in row['workers'])
            assert sorted(row['files']) == sorted(row['module_ms']) == sorted(
                m for w in row['workers'] for m in w['files'])
            files += row['files']
            for slot,worker in enumerate(row['workers']):
                key = backend,index,slot
                modules[key] = (row['registry_sha256'],worker['files'])
                test_counts[key] = worker['cases']
        assert len(files) == len(set(files)) == 231
    jobs = run['jobs']
    checks = Counter((j['name'],j['conclusion']) for j in jobs)
    assert checks['verify / gate','success']==1
    assert all(j['conclusion'] in ('success','skipped') for j in jobs)
    active = [j for j in jobs if j['conclusion']=='success']
    browsers = [j for j in active if ' / browser-ui (' in j['name']]
    rules = [j for j in active if ' / campaign-rules (' in j['name']]
    expected = 8 if int(rid) in (CONTROL,SCHEDULED,51999249026,52003120258) else 10
    assert len(browsers)==expected and len(rules)==12
    assert {(c['project'],c['shard']) for c in summary['cases']} == {
        (p,i) for p in ('touch-chromium','desktop-chromium') for i in range(1,expected//2+1)}
    steps = [s for j in browsers for s in j['steps'] if s['name'].startswith('Show the selected scope')]
    assert len(steps)==expected and all(s['conclusion']=='success' for s in steps)
    def checkout(group):
        return sum(elapsed(s) for j in group for s in j['steps'] if s['name'].startswith('Run actions/checkout@'))
    stats = dict(workflow_seconds=seconds(run['created_at'],run['updated_at']),
        all_runner_seconds=sum(map(elapsed,active)), browser_runner_seconds=sum(map(elapsed,browsers)),
        campaign_runner_seconds=sum(map(elapsed,rules)), checkout_seconds=checkout(active),
        campaign_checkout_seconds=checkout(rules), browser_step_max_seconds=max(map(elapsed,steps)),
        last_campaign_finish_seconds=max(seconds(run['created_at'],j['completed_at']) for j in rules),
        last_browser_finish_seconds=max(seconds(run['created_at'],j['completed_at']) for j in browsers),
        browser_max_queue_seconds=max(seconds(j['created_at'],j['started_at']) for j in browsers))
    return stats, checks, cases, modules, test_counts


def compare(other, control=CONTROL):
    a, jobs, browser, modules, before = check(control)
    b, actual_jobs, actual_browser, actual_modules, after = check(other)
    if int(other) not in (51999249026,52003120258):
        for device in ('touch-chromium','desktop-chromium'):
            jobs[(f'verify / browser-ui ({device}, 5)', 'success')] += 1
    assert jobs == actual_jobs and browser == actual_browser and modules == actual_modules
    for key, count in before.items():
        assert after[key] == count + (2 if 'tests/test_remake_ci_shards.py' in modules[key][1] else 0)
    result = {k: [a[k],b[k],round(100*(b[k]-a[k])/a[k],2) if a[k] else None] for k in a}
    result['tests_per_backend'] = {backend:[sum(n for k,n in counts.items() if k[0]==backend)
        for counts in (before,after)] for backend in ('python','rust')}
    result['both_lower'] = all(b[k] < a[k] for k in ('workflow_seconds','all_runner_seconds'))
    result['within_23_minutes'] = b['workflow_seconds'] <= 23*60
    return result


if __name__=='__main__':
    print(json.dumps(compare(*map(int, sys.argv[1:])) if sys.argv[1:] else check(CONTROL)[0],indent=2))

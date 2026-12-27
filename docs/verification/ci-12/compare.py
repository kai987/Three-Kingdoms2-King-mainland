"""Verify identical test inventories and recompute CI totals from public receipts."""
from collections import Counter
from datetime import datetime
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parent
CONTROL = '52028056452'


def seconds(a, b):
    return int((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds())


def elapsed(row):
    return seconds(row['started_at'], row['completed_at'])


def read(folder, name):
    return json.loads((folder / (name+'.json')).read_text())


def check(rid):
    folder = ROOT / rid
    run = read(folder, 'jobs')
    assert str(run['id']) == rid and run['conclusion'] == 'success' and run['run_attempt'] == 1
    if rid == CONTROL:
        assert run['tree'] == 'a67b011205a5d6f25e29a7739177b1148dcceddb'
    else:
        assert run['event'] == 'workflow_dispatch' and run['tested_sha'] == run['head_sha']
    summary = read(folder, 'browser')
    assert summary['commit'] == run['tested_sha']
    cases = Counter((r['project'], r['id'], r['title'], r['shard']) for r in summary['cases'])
    assert len(cases) == summary['executions'] == 172 and set(cases.values()) == {1}
    assert all([a['status'] for a in r['attempts']]==['passed'] for r in summary['cases'])
    assert len(summary['shards']) == 10
    inventories, test_counts = {}, {}
    worker_gap_ms = 0
    for backend in ('python','rust'):
        names = []
        count = 0
        for index in range(1,7):
            row = read(folder, f'{backend}-{index}')
            assert (row['backend'],row['shard']) == (backend,index) and row['passed']
            assert len(row['workers']) == 2 and all(w['passed'] for w in row['workers'])
            assert sorted(row['files']) == sorted(row['module_ms']) == sorted(
                f for w in row['workers'] for f in w['files'])
            names += [(f,row['registry_sha256']) for f in row['files']]
            count += sum(w['cases'] for w in row['workers'])
            left, right = (sum(row['module_ms'][k] for k in w['files']) for w in row['workers'])
            worker_gap_ms += abs(left-right)
        assert len(names) == len(set(names)) == 237
        inventories[backend] = sorted(names)
        test_counts[backend] = count
    jobs = run['jobs']
    checks = Counter((j['name'],j['conclusion']) for j in jobs)
    assert checks['verify / gate', 'success'] == 1
    assert all(j['conclusion'] in ('success','skipped') for j in jobs)
    active = [j for j in jobs if j['conclusion']=='success']
    browsers = [j for j in active if ' / browser-ui (' in j['name']]
    rules = [j for j in active if ' / campaign-rules (' in j['name']]
    assert len(browsers) == 10 and len(rules)==12
    def steps(group,prefix):
        return [elapsed(step) for job in group for step in job['steps']
                if step['name'].startswith(prefix) and step['conclusion']=='success']
    build, = [j for j in active if j['name']=='verify / web-build']
    upload, = steps([build],'Run actions/upload-artifact@')
    start=run['created_at']
    stats = dict(
        workflow_seconds=seconds(start,run['updated_at']),
        all_runner_seconds=sum(map(elapsed,active)),
        browser_runner_seconds=sum(map(elapsed,browsers)),
        campaign_runner_seconds=sum(map(elapsed,rules)),
        cumulative_worker_gap_ms=worker_gap_ms,
        campaign_test_seconds=sum(steps(rules,'Campaign behavior')),
        checkout_seconds=sum(steps(active,'Run actions/checkout@')),
        web_build_seconds=elapsed(build),
        upload_seconds=upload,
        artifact_bytes=run['candidate']['size_in_bytes'],
        download_steps_seconds=sum(steps(active,'Run actions/download-artifact@')),
        max_browser_step_seconds=max(steps(browsers,'Show the selected scope')),
        last_campaign_finish_seconds=max(seconds(start,j['completed_at']) for j in rules),
        last_browser_finish_seconds=max(seconds(start,j['completed_at']) for j in browsers),
        browser_max_queue_seconds=max(seconds(j['created_at'],j['started_at']) for j in browsers))
    return stats, checks, cases, inventories, test_counts


def compare(other):
    a, jobs, cases, modules, before = check(CONTROL)
    b, actual, observed, new, after = check(other)
    assert jobs == actual and cases == observed and modules == new
    assert all(after[key]==count+3 for key,count in before.items())
    result = {k:[a[k],b[k],round(100*(b[k]-a[k])/a[k],2) if a[k] else None] for k in a}
    result['tests_per_backend'] = {key:[before[key],after[key]] for key in before}
    result['within_size_budget'] = b['artifact_bytes']<=1.02*a['artifact_bytes']
    result['both_lower'] = all(b[k]<a[k] for k in ('workflow_seconds','all_runner_seconds'))
    return result


if __name__=='__main__':
    print(json.dumps(compare(sys.argv[1]) if sys.argv[1:] else check(CONTROL)[0], indent=2))

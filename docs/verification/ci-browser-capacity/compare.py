"""Recompute from the saved job timestamps and mandatory browser reports, offline."""
from collections import Counter
import datetime
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parent
control_id = '51970041580'


def seconds(start, end):
    def parse(t):
        return datetime.datetime.fromisoformat(t.replace('Z', '+00:00'))
    return int((parse(end) - parse(start)).total_seconds())


def read(run_id):
    run = json.loads((root / (run_id + '.json')).read_bytes())
    timings = json.loads((root / (run_id + '-browser.json')).read_bytes())
    assert str(run['id']) == run_id and run['run_attempt'] == 1 and run['conclusion'] == 'success'
    assert run['verified_sha'] == timings['commit']
    jobs = run['jobs']
    gate = Counter((j['name'], j['conclusion']) for j in jobs)
    assert gate['verify / gate', 'success'] == 1
    browser = [j for j in jobs if ' / browser-ui (' in j['name']]
    assert len(browser) == 8
    steps = [j['steps'][0] for j in browser]
    assert all(len(j['steps']) == 1 and j['conclusion'] == 'success' for j in browser)
    assert all(s['conclusion'] == 'success' for s in steps)
    cases = timings['cases']
    membership = Counter((c['project'], c['id'], c['title']) for c in cases)
    assert len(membership) == len(cases) == timings['executions'] == 172
    assert all([a['status'] for a in c['attempts']] == ['passed'] for c in cases)
    serial = {(c['project'], c['shard']) for c in cases if c['id'] in
              ('facilities', 'command-books', 'order-confirmation-allocation')}
    serial_count = sum((c['project'], c['shard']) in serial for c in cases)
    start = run['created_at']
    campaign = [j for j in jobs if ' / campaign-rules (' in j['name']]
    assert len(campaign) == 12
    def elapsed(row):
        return seconds(row['started_at'], row['completed_at'])
    stats = dict(workflow_seconds=seconds(start, run['updated_at']),
                 slowest_browser_step_seconds=max(map(elapsed, steps)),
                 browser_job_seconds=sum(map(elapsed, browser)),
                 all_job_seconds=sum(elapsed(j) for j in jobs if j['conclusion'] == 'success'),
                 campaign_done_seconds=max(seconds(start, j['completed_at']) for j in campaign),
                 browser_done_seconds=max(seconds(start, j['completed_at']) for j in browser),
                 serial_cases=serial_count)
    return stats, gate, membership


def compare(run_id):
    a, checks, cases = read(control_id)
    b, other, actual = read(run_id)
    assert checks == other and cases == actual
    result = {key: [a[key], b[key], round((b[key] / a[key] - 1) * 100, 2)] for key in a}
    result['meets_target'] = (10*b['workflow_seconds'] <= 9*a['workflow_seconds']
                              and 10*b['slowest_browser_step_seconds'] <= 9*a['slowest_browser_step_seconds']
                              and b['browser_job_seconds'] <= a['browser_job_seconds'])
    return result


if __name__ == '__main__':
    print(json.dumps(compare(sys.argv[1]), indent=2))

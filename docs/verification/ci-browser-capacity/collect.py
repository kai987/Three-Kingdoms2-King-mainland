"""Refresh public GitHub timing data with gh while the artifacts are available."""
import json
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
repo = 'kai987/Three-Kingdoms2-King-mainland'


def gh(*args):
    return subprocess.check_output(['gh', *args])


def save(name, value):
    (root / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def fields(row, names):
    return {name: row[name] for name in names.split()}


for run_id in sys.argv[1:]:
    api = 'repos/' + repo + '/actions/runs/' + str(int(run_id))
    run = json.loads(gh('api', api))
    jobs = json.loads(gh('api', api + '/jobs?per_page=100'))
    assert len(jobs['jobs']) == jobs['total_count']
    stamp = fields(run, 'id html_url event head_sha run_attempt created_at run_started_at updated_at conclusion')
    stamp['jobs'] = []
    for job in jobs['jobs']:
        row = fields(job, 'id name started_at completed_at conclusion')
        row['steps'] = [fields(s, 'name started_at completed_at conclusion') for s in job['steps']
                        if s['name'] == 'Show the selected scope and execute actual browser controls']
        stamp['jobs'].append(row)
    save(run_id + '.json', stamp)
    if stamp['conclusion'] != 'success':
        continue
    folder = root / run_id
    if not folder.exists():
        gh('run', 'download', run_id, '--repo', repo, '-p', 'browser-timing-summary-*', '-D', str(folder))
    reports = list(folder.glob('*/summary.json'))
    assert len(reports) == 1
    timings = json.loads(reports[0].read_bytes())
    assert len(timings['cases']) == timings['executions']
    sha = timings['commit']
    stamp['verified_sha'] = sha
    stamp['verified_tree'] = gh('api', f'repos/{repo}/git/commits/{sha}', '--jq', '.tree.sha').decode().strip()
    save(run_id + '.json', stamp)
    (root / (run_id + '-browser.json')).write_bytes(reports[0].read_bytes())

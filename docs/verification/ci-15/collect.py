"""Collect public GitHub metadata and bounded test receipts, never gameplay saves."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
REPO = 'kai987/Three-Kingdoms2-King-mainland'


def gh(*args):
    return subprocess.check_output(['gh', *args], text=True)


def subset(row, keys):
    return {k: row[k] for k in keys.split()}


def collect(run_id):
    api = f'repos/{REPO}/actions/runs/{int(run_id)}'
    run = json.loads(gh('api', api))
    assert run['status'] == 'completed' and run['path'] == '.github/workflows/remake.yml'
    stamp = subset(run, 'id html_url event path head_sha head_branch run_attempt created_at updated_at conclusion')
    jobs = json.loads(gh('api', api + '/jobs?per_page=100'))
    assert jobs['total_count'] == len(jobs['jobs'])
    stamp['jobs'] = []
    for job in jobs['jobs']:
        row = subset(job, 'id name conclusion created_at started_at completed_at')
        row['steps'] = [subset(step, 'name started_at completed_at conclusion') for step in job['steps']]
        stamp['jobs'].append(row)
    target = ROOT / str(run_id)
    target.mkdir(exist_ok=True)
    (target / 'jobs.json').write_text(json.dumps(stamp, indent=2) + '\n')
    if run['conclusion'] != 'success':
        return
    sha = run['head_sha']
    # Calibration PR 162 published receipts for its synthetic merge commit.
    if run['id'] == 52542079556 and run['event']=='pull_request':
        sha = '61760e0f99c6457a9a4e32c01aa77245f458446a'
    artifacts = json.loads(gh('api', api+'/artifacts?per_page=100'))['artifacts']
    candidate, = [r for r in artifacts if r['name']=='candidate-web-'+sha]
    stamp['candidate'] = subset(candidate, 'name size_in_bytes digest')
    stamp['tree'] = gh('api', f'repos/{REPO}/git/commits/{sha}', '--jq', '.tree.sha').strip()
    (target / 'jobs.json').write_text(json.dumps(stamp, indent=2) + '\n')
    with TemporaryDirectory() as temp:
        gh('run', 'download', str(run_id), '--repo', REPO, '-D', temp,
           '-p', f'campaign-timings-*-{sha}-attempt-{run["run_attempt"]}', '-p', 'browser-timing-summary-' + sha,
           '-p', 'test-plan-' + sha)
        for glob, output in [('browser-timing-summary-*/summary.json', 'browser.json'), ('test-plan-*/test-plan.json', 'plan.json')]:
            source, = Path(temp).glob(glob)
            (target / output).write_bytes(source.read_bytes())
        sources = list(Path(temp).glob('campaign-timings-*/campaign-timings.json'))
        assert len(sources) == 12
        for src in sources:
            row = json.loads(src.read_bytes())
            key = row['backend'], row['shard']
            assert key[0] in ('rust','python') and key[1] in range(1,7)
            (target / ('%s-%s.json' % key)).write_bytes(src.read_bytes())


if __name__ == '__main__':
    for number in sys.argv[1:]:
        collect(number)

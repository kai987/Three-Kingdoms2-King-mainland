"""Refresh the public receipts with gh while GitHub retains artifacts."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
REPO = 'kai987/Three-Kingdoms2-King-mainland'


def gh(*args):
    return subprocess.check_output(['gh', *args])


def subset(row, keys):
    return {k: row[k] for k in keys.split()}


def collect(rid):
    api = f'repos/{REPO}/actions/runs/{int(rid)}'
    run = json.loads(gh('api', api))
    stamp = subset(run, 'id html_url event head_sha run_attempt created_at updated_at conclusion')
    jobs = json.loads(gh('api', api + '/jobs?per_page=100'))
    assert jobs['total_count'] == len(jobs['jobs'])
    stamp['jobs'] = []
    for job in jobs['jobs']:
        row = subset(job, 'id name conclusion created_at started_at completed_at')
        row['steps'] = [subset(step, 'name started_at completed_at conclusion') for step in job['steps']
                        if step['name'].startswith(('Run actions/checkout@', 'Show the selected scope',
                                                   'Run actions/download-artifact@', 'Campaign behavior with',
                                                   'Run actions/upload-artifact@', 'Check save compatibility',
                                                   'Build the candidate once'))]
        stamp['jobs'].append(row)
    target = ROOT / str(rid)
    target.mkdir(exist_ok=True)
    (target / 'jobs.json').write_text(json.dumps(stamp, indent=2) + '\n')
    if run['conclusion'] != 'success':
        return
    sha = run['head_sha']
    files=json.loads(gh('api', api+'/artifacts?per_page=100'))['artifacts']
    if run['event']=='pull_request':
        sha,=[r['name'].removeprefix('browser-timing-summary-') for r in files if r['name'].startswith('browser-timing-summary-')]
    candidate,=[r for r in files if r['name']=='candidate-web-'+sha]
    stamp['candidate']=subset(candidate, 'name size_in_bytes digest')
    stamp['tested_sha']=sha
    stamp['tree']=gh('api',f'repos/{REPO}/git/commits/{sha}','--jq','.tree.sha').decode().strip()
    (target / 'jobs.json').write_text(json.dumps(stamp, indent=2) + '\n')
    with TemporaryDirectory() as temp:
        gh('run', 'download', str(rid), '--repo', REPO, '-D', temp,
           '-p', f'campaign-timings-*-{sha}-attempt-{run["run_attempt"]}', '-p', 'browser-timing-summary-' + sha)
        browser, = Path(temp).glob('browser-timing-summary-*/summary.json')
        (target / 'browser.json').write_bytes(browser.read_bytes())
        for src in Path(temp).glob('campaign-timings-*/campaign-timings.json'):
            row = json.loads(src.read_bytes())
            key = row['backend'], row['shard']
            assert key[0] in ('rust','python') and key[1] in range(1,7)
            (target / ('%s-%s.json' % key)).write_bytes(src.read_bytes())


if __name__ == '__main__':
    for number in sys.argv[1:]:
        collect(number)

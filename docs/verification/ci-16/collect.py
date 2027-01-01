"""Collect public GitHub metadata and bounded test receipts, never gameplay saves."""
import json
from hashlib import sha256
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
    artifacts = json.loads(gh('api', api+'/artifacts?per_page=100'))['artifacts']
    if run['event']=='pull_request':
        # GitHub names PR artifacts for its synthetic merge, distinct from the branch HEAD.
        name, = [r['name'] for r in artifacts if r['name'].startswith('candidate-web-')]
        sha = name.removeprefix('candidate-web-')
        assert len(sha)==40 and all(c in '0123456789abcdef' for c in sha)
        stamp['merge_sha'] = sha
    candidate, = [r for r in artifacts if r['name']=='candidate-web-'+sha]
    stamp['candidate'] = subset(candidate, 'name size_in_bytes digest')
    stamp['tree'] = gh('api', f'repos/{REPO}/git/commits/{sha}', '--jq', '.tree.sha').strip()
    (target / 'jobs.json').write_text(json.dumps(stamp, indent=2) + '\n')
    with TemporaryDirectory() as temp:
        gh('run', 'download', str(run_id), '--repo', REPO, '-D', temp,
           '-p', f'campaign-timings-*-{sha}-attempt-{run["run_attempt"]}', '-p', 'browser-timing-summary-' + sha,
           '-p', 'test-plan-' + sha, '-p', f'campaign-soak-parity-{sha}-attempt-{run["run_attempt"]}')
        merged, = Path(temp).glob('campaign-soak-parity-*/merged.json')
        soak = json.loads(merged.read_bytes())
        assert soak['head']==sha and str(soak['run_id'])==str(run_id) and int(soak['run_attempt'])==1
        proof = subset(soak, 'schema policy failures execution_count')
        proof['cases'] = []
        for case in soak['cases']:
            marker = subset(case, 'case seed backends parity')
            marker['sha256'] = sha256(json.dumps(case,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
            proof['cases'].append(marker)
        (target / 'soak.json').write_text(json.dumps(proof, indent=2)+'\n')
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

"""Compare two full dispatches offline. --fetch retrieves only their small reports."""
from datetime import datetime
import gzip
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'tools/ci'))
from verified_web import validate_record

REPO = 'kai987/Three-Kingdoms2-King-mainland'
RUNS = {
    931: (50728526745, '004ac7b30d2840a04fc93e5c87da0fd380858b85', 'codex/ci-spot-independent'),
    933: (50732554012, '8819daa36b69df38e8f73cbbb33b641068de89ad', 'codex/ci-browser-rebalance'),
}
DEVICES = ('desktop-chromium', 'touch-chromium')
UI = {f'browser-ui ({p}, {n})' for p in DEVICES for n in range(1, 5)}
RULES = {f'campaign-rules ({p}, {n})' for p in ('python', 'rust') for n in range(1, 7)}
SOAK = {'campaign-soak'} | {f'campaign-soak-replay ({era}, {seed}, {backend})'
    for era in ('early', 'middle', 'late') for seed in (3, 2026)
    for backend in (('rust', 'python') if era == 'middle' else ('both',))}
ACTIVE = UI | RULES | SOAK | {'gate', 'scope', 'native-rules', 'source-and-browser',
                              'resupply-ui', 'web-build', 'wasm-parity'}


def check(value, message):
    if not value:
        raise ValueError(message)


def fetch(number, folder):
    rid, head, _ = RUNS[number]
    fields = 'number,databaseId,status,event,headBranch,headSha,attempt,createdAt,updatedAt,conclusion,jobs'
    info = subprocess.check_output(['gh', 'run', 'view', str(rid), '-R', REPO,
                                    '--attempt', '1', '--json', fields])
    data = {'run': json.loads(info)}
    check(data['run']['status'] == 'completed', 'Workflow not finished')
    if data['run']['conclusion'] == 'success':
        with TemporaryDirectory() as tmp:
            subprocess.run(['gh', 'run', 'download', str(rid), '-R', REPO, '-D', tmp,
                            '-p', f'campaign-soak-parity-{head}-attempt-1',
                            '-p', f'verified-candidate-{head}-attempt-1',
                            '-p', f'browser-timing-summary-{head}'], check=True)
            for path in Path(tmp).rglob('*.json'):
                if path.name in ('suggested-case-durations.json', 'summary.json'):
                    continue
                check(path.stem not in data, 'Duplicate report')
                data[path.stem] = json.loads(path.read_bytes())
    payload = json.dumps(data, sort_keys=True, separators=(',', ':')).encode()
    (folder / f'{number}.json.gz').write_bytes(gzip.compress(payload, mtime=0))


def sec(t):
    return int(datetime.fromisoformat(t.replace('Z', '+00:00')).timestamp())


def read(number):
    data = json.loads(gzip.decompress((HERE / f'{number}.json.gz').read_bytes()))
    run = data['run']
    rid, head, branch = RUNS[number]
    check((run['number'], run['databaseId'], run['headSha'], run['headBranch'], run['event'],
           run['attempt'], run['status'], run['conclusion']) ==
          (number, rid, head, branch, 'workflow_dispatch', 1, 'completed', 'success'), 'Unpaired run')
    record = validate_record(data['verified-candidate'], head=head, run_id=rid, attempt=1)
    start, end = sec(run['createdAt']), sec(run['updatedAt'])
    jobs = {j['name'].removeprefix('verify / '): j for j in run['jobs']}
    check(len(jobs) == len(run['jobs']) and
          {k for k, j in jobs.items() if j['conclusion'] != 'skipped'} == ACTIVE, 'Wrong jobs')
    for key in ACTIVE:
        j = jobs[key]
        check(j['conclusion'] == 'success' and j['status'] == 'completed' and
              start <= sec(j['startedAt']) <= sec(j['completedAt']) <= end, key)

    def begin(name):
        return sec(jobs[name]['startedAt']) - start

    def finish(name):
        return sec(jobs[name]['completedAt']) - start

    def duration(name):
        return finish(name) - begin(name)

    def ready(group):
        return max(map(finish, group))

    tests = ACTIVE - {'gate'}
    check(begin('gate') >= ready(tests), 'Premature gate')
    checks = sorted(tests)
    parity = data['merged']
    check((parity['head'], parity['run_id'], parity['run_attempt'], parity['execution_count'],
           parity['failures']) == (head, rid, 1, 8, []), 'Incomplete soak')
    cases = parity['cases']
    check(len(cases) == 6 and sorted((r['case'], r['seed']) for r in cases if r['parity'] is True) ==
          [(e, s) for e in ('early', 'late', 'middle') for s in (3, 2026)], 'Invalid parity')
    # The repository's actual timing gate checks case titles, IDs and exact assignments.
    subprocess.run(['node', str(HERE / 'verify.cjs'), str(number)], check=True, cwd=ROOT)
    first = min(map(begin, ACTIVE))
    artifact, = [s for s in jobs['gate']['steps'] if s['number'] == 12]
    check(artifact['name'].startswith('Run actions/download-artifact@') and
          artifact['conclusion'] == 'success', 'Gate artifact step changed')
    result = dict(gate_web_download_s=sec(artifact['completedAt'])-sec(artifact['startedAt']),
                  workflow_s=end-start, first_job_s=first, after_first_start_s=end-start-first,
                  tests_ready_s=ready(tests), last=max(checks, key=finish), gate_s=duration('gate'),
                  runner_s=sum(map(duration, ACTIVE)), web_ready_s=finish('web-build'),
                  rules_ready_s=ready(RULES), soak_ready_s=ready(SOAK),
                  browser_ready_s=ready(UI), browser_peak_s=max(map(duration, UI)),
                  browser_window_s=ready(UI)-min(map(begin, UI)), browser_runner_s=sum(map(duration, UI)),
                  browser_range_s=max(map(duration, UI))-min(map(duration, UI)),
                  browser_jobs_s={p: [duration(f'browser-ui ({p}, {i})') for i in range(1, 5)] for p in DEVICES},
                  web_content_sha256=record['content_sha256'], completed_jobs=len(ACTIVE))
    return result, json.dumps(cases, sort_keys=True, allow_nan=False)


def compare():
    original, prior_cases = read(931)
    candidate, cases = read(933)
    check(prior_cases == cases, 'Campaign replays differ')
    paths = ['game', 'source', 'crates', '.github/workflows', 'tests/browser_ui.spec.mjs',
             'tests/browser_soldier_ui.spec.mjs', 'tools/browser-tests/cases.json',
             'tools/browser-tests/playwright.config.mjs', 'tools/browser-tests/case-durations.json']
    subprocess.run(['git', 'diff', '--exit-code', RUNS[931][1], RUNS[933][1], '--', *paths],
                   cwd=ROOT, check=True)
    metrics = ['workflow_s', 'after_first_start_s', 'tests_ready_s', 'runner_s',
               'browser_peak_s', 'browser_ready_s', 'browser_window_s', 'browser_runner_s']
    changes = {k: dict(saved_s=original[k]-candidate[k],
                       saved_pct=round(100*(original[k]-candidate[k])/original[k], 2)) for k in metrics}
    targets = {k: candidate[k]*100 <= original[k]*cap for k, cap in
               [('workflow_s', 95), ('browser_peak_s', 95), ('runner_s', 105)]}
    return dict(control=original, candidate=candidate, savings=changes, targets_met=targets,
                identical_replays=True, cases_per_device=84)


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '--fetch':
        fetch(int(sys.argv[2]), Path(sys.argv[3]))
    elif len(sys.argv) == 1:
        print(json.dumps(compare(), sort_keys=True, indent=2))
    else:
        sys.exit('report.py [--fetch 931|933 output_directory]')

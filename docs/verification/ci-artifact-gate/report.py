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
from verified_web import artifact_endpoint, validate_record, verify_metadata

REPO = 'kai987/Three-Kingdoms2-King-mainland'
RUNS = {
    934: (50735638128, '3e139339307510bd568d3bbf6d08ba4d1c31d853', 'codex/ci-artifact-gate'),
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
        endpoint = artifact_endpoint(REPO, data['verified-candidate'])
        artifact = json.loads(subprocess.check_output(['gh', 'api', endpoint]))
        data['metadata'] = {k: artifact[k] for k in
                            ('id', 'name', 'digest', 'expired', 'size_in_bytes', 'workflow_run')}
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
    metadata = data['metadata']
    verify_metadata(record, metadata)
    check(metadata['workflow_run']['head_sha'] == head and metadata['size_in_bytes'] > 0,
          'Unpaired candidate metadata')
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
    def step(job, n, name, outcome='success'):
        row, = [s for s in jobs[job]['steps'] if s['number'] == n]
        check(row['name'].startswith(name) and row['conclusion'] == outcome, name)
        return sec(row['completedAt']) - sec(row['startedAt']) if outcome == 'success' else 0

    download = 'Run actions/download-artifact@'
    browser_downloads = [step(job, 6, download) for job in sorted(UI)]
    parity_download = step('wasm-parity', 6, download)
    step('wasm-parity', 7, 'Verify the exact candidate and compare WASM with CPU replay')
    step('gate', 10, 'Verify complete timing coverage and report measured shard costs')
    final = step('gate', 13, 'Verify the original candidate after every required check passed')
    step('gate', 14, 'Upload the verified candidate record')
    if number == 934:
        lines = (HERE / 'confirmation.txt').read_text().splitlines()
        check([line.split('Z ', 1)[-1] for line in lines] == [
            'Matched post-replay bytes and live GitHub artifact metadata',
            f'Verified candidate {record["artifact_id"]}, content SHA-256 {record["content_sha256"]}'
        ], 'Confirmation log differs from the gate record')
        recheck = step('wasm-parity', 8, 'Recheck downloaded candidate bytes after replay')
        gate_download = step('gate', 12, 'Download candidate for direct gate verification', 'skipped')
    else:
        recheck = 0
        gate_download = step('gate', 12, download)
    tail = 'campaign-rules (python, 4)'
    result = dict(python_4_start_s=begin(tail), python_4_runtime_s=duration(tail),
                  python_4_end_s=finish(tail), gate_web_download_s=gate_download, gate_confirmation_s=final,
                  gate_wait_s=begin('gate')-ready(tests), after_tests_s=end-start-ready(tests),
                  recheck_s=recheck, candidate_archive_bytes=metadata['size_in_bytes'],
                  web_downloads=len(browser_downloads)+1+int(number == 933),
                  web_download_runner_s=sum(browser_downloads)+parity_download+gate_download,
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
    original, prior_cases = read(933)
    candidate, cases = read(934)
    check(prior_cases == cases, 'Campaign replays differ')
    paths = ['game', 'source', 'crates', '.github/workflows/pages.yml', '.github/workflows/remake.yml',
             'tests/browser_ui.spec.mjs', 'tests/browser_soldier_ui.spec.mjs', 'tools/browser-tests',
             'tools/ci/gate.py', 'tools/ci/run_campaign_tests.py']
    subprocess.run(['git', 'diff', '--exit-code', RUNS[933][1], RUNS[934][1], '--', *paths],
                   cwd=ROOT, check=True)
    metrics = ['workflow_s', 'after_first_start_s', 'tests_ready_s', 'runner_s',
               'gate_s', 'after_tests_s', 'gate_web_download_s', 'web_download_runner_s']
    changes = {k: dict(saved_s=original[k]-candidate[k],
                       saved_pct=round(100*(original[k]-candidate[k])/original[k], 2)) for k in metrics}
    targets = {k: candidate[k]*100 <= original[k]*cap for k, cap in
               [('workflow_s', 98), ('gate_s', 60), ('runner_s', 105)]}
    return dict(control=original, candidate=candidate, savings=changes, targets_met=targets,
                identical_replays=True, cases_per_device=84, avoided_bytes=candidate['candidate_archive_bytes'])


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '--fetch':
        fetch(int(sys.argv[2]), Path(sys.argv[3]))
    elif len(sys.argv) == 1:
        print(json.dumps(compare(), sort_keys=True, indent=2))
    else:
        sys.exit('report.py [--fetch 933|934 output_directory]')

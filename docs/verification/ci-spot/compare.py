"""Recompute a paired shadow trial from the job clock and eight distinct receipts."""
import argparse
from datetime import datetime
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'tools/ci'))
import spot

RUN = 50721590630
HEAD = '2982f4158ef6cf85bf0a063f1c4b80bf5074f452'
REPO = 'kai987/Three-Kingdoms2-King-mainland'
COMMON = {'scope', 'native-rules', 'source-and-browser', 'web-build', 'resupply-ui', 'wasm-parity'}
FULL = ({'campaign-soak'}
        | {f'campaign-rules ({b}, {n})' for b in ('python', 'rust') for n in range(1, 7)}
        | {f'browser-ui ({d}-chromium, {n})' for d in ('desktop', 'touch') for n in range(1, 5)}
        | {f'campaign-soak-replay ({era}, {seed}, {backend})'
           for era in ('early', 'middle', 'late') for seed in (3, 2026)
           for backend in (('rust', 'python') if era == 'middle' else ('both',))})
SPOT = {f'spot-trial ({lane})' for lane in spot.LANES}
IGNORE = {'offline-evidence', 'docs-check', 'scoped-tests'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def capture():
    fields = 'number,databaseId,status,event,headBranch,headSha,attempt,createdAt,updatedAt,conclusion,jobs'
    cmd = ['gh', 'run', 'view', str(RUN), '-R', REPO, '--attempt', '1', '--json', fields]
    run = json.loads(subprocess.check_output(cmd, cwd=ROOT))
    require(run['status'] == 'completed', 'Run not finished')
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['gh', 'run', 'download', str(RUN), '-R', REPO, '-D', tmp,
                        '-p', f'spot-*-{HEAD}-attempt-1'], cwd=ROOT, check=True)
        rows = [json.loads(f.read_text()) for f in sorted(Path(tmp).glob('*/*.json'))]
    return {'run': run, 'receipts': rows}


def sec(timestamp):
    return int(datetime.fromisoformat(timestamp.replace('Z', '+00:00')).timestamp())


def compare(data):
    run, receipts = data['run'], data['receipts']
    require((run['databaseId'], run['attempt'], run['number'], run['headSha'], run['status'],
             run['event'], run['headBranch']) == (RUN, 1, 929, HEAD, 'completed', 'workflow_dispatch',
                                                 'codex/ci-spot-trial'), 'Wrong trial')
    jobs = {j['name'].removeprefix('verify / '): j for j in run['jobs']}
    require(len(jobs) == len(run['jobs']) and set(jobs) == COMMON | FULL | SPOT | IGNORE | {'gate'},
            'Missing, duplicate or unexpected job')
    require(all(jobs[name]['conclusion'] == 'skipped' for name in IGNORE), 'Unexpected scope')
    for name in set(jobs) - IGNORE:
        job = jobs[name]
        require(job['status'] == 'completed' and job['conclusion'] in ('success', 'failure')
                and sec(job['completedAt']) >= sec(job['startedAt']) >= sec(run['createdAt']),
                f'Unpaired clock or incomplete job {name}')
    plan = json.loads(json.dumps(spot.selection(run['number'])))
    require(sorted(r['lane'] for r in receipts) == sorted(spot.LANES), 'Missing or duplicate receipts')
    devices = {'desktop': [], 'touch': []}
    failed = []
    for row in receipts:
        lane = row['lane']
        require((row['schema'], row['plan'], row['head'], row['run'], row['attempt']) ==
                ('spot-v1', plan, HEAD, str(RUN), '1'), 'Wrong evidence for ' + lane)
        result = row['result']
        job = jobs[f'spot-trial ({lane})']
        steps = [s['conclusion'] for s in job['steps'] if s['name'] == 'Run independent spot checks']
        require(type(result['passed']) is bool and steps == ['success' if result['passed'] else 'failure'],
                'Inconsistent spot result ' + lane)
        if not result['passed']:
            failed.append(lane)
        if lane in ('python', 'rust'):
            require(sorted(result['module_ms']) == plan['modules'] and result['tests'] > 0, lane)
        elif lane.startswith('replay'):
            require([result['case'], result['seed']] == plan['replays'][int(lane[-1])-1], lane)
        else:
            require(not result['passed'] or result['failed'] == [], lane)
            devices[lane.split('-')[0]].extend(result['ids'])
    for device, ids in devices.items():
        require(sorted(ids) == plan['browser'], f'Incomplete or duplicate cases on {device}')

    start = sec(run['createdAt'])
    def end(names):
        return max(sec(jobs[n]['completedAt']) for n in names) - start

    def cost(names):
        return sum(sec(jobs[n]['completedAt']) - sec(jobs[n]['startedAt']) for n in names)

    def latest(names):
        return max(sorted(names), key=lambda n: jobs[n]['completedAt'])

    def savings(full, sample):
        return dict(full_s=full, sample_s=sample, saved_s=full-sample,
                    reduction_pct=round(100*(full-sample)/full, 2))

    def failures(names):
        return sorted(n for n in names if jobs[n]['conclusion'] != 'success')

    def queue(names, prerequisite):
        ready = end(prerequisite)
        return {name:sec(jobs[name]['startedAt'])-start-ready for name in sorted(names)}

    control, trial = COMMON | FULL, COMMON | SPOT
    base_fail = failures(control)
    sample_fail = failures(COMMON) + failed
    gate = jobs['gate']['conclusion']
    require((gate == 'success') == (not base_fail), 'Gate differs from upstream results')
    require((run['conclusion'] == 'success') == (gate == 'success' and not base_fail),
            'Unexplained workflow conclusion')
    references = json.loads(gzip.decompress((HERE / 'baselines.json.gz').read_bytes()))
    baselines = {}
    for ref in references:
        require(ref['attempt'] == 1 and ref['conclusion'] == 'success'
                and {j['name'].removeprefix('verify / ') for j in ref['jobs']} == control | {'gate'}
                and all(j['conclusion'] == 'success' for j in ref['jobs']), 'Unexpected baseline')
        baselines[ref['databaseId']] = dict(
            wall_s=sec(ref['updatedAt'])-sec(ref['createdAt']),
            runner_s=sum(sec(j['completedAt'])-sec(j['startedAt']) for j in ref['jobs']))
    # Hold all measured durations fixed and remove only the eight workers'
    # dispatch waits. A scheduling sensitivity check, not a standalone PR run.
    no_queue = max(end(COMMON), end({'web-build', 'native-rules'}) + max(cost({n}) for n in SPOT))
    return dict(run=RUN, rotation=run['number'], full_gate=gate, full_fail=base_fail,
                estimate_no_spot_queue_s=no_queue,
                previous_full_runs=baselines,
                sample_fail=sample_fail, full_red_sample_green=bool(base_fail and not sample_fail),
                comparable_green=not base_fail and not sample_fail and gate == 'success',
                ready=savings(end(control), end(trial)), runner=savings(cost(control), cost(trial)),
                common_s=cost(COMMON), trial_extra_s=cost(SPOT), full_gate_ready_s=end({'gate'}),
                workflow_s=sec(run['updatedAt'])-start, full_last=latest(control),
                full_gate_cost_s=cost({'gate'}), spot_wait_s=queue(SPOT, {'native-rules', 'web-build'}),
                full_gate_overhead_s=end({'gate'})-end(control),
                sample_last=latest(trial), common_ready_s=end(COMMON),
                groups={key:dict(ready_s=end(names), runner_s=cost(names))
                        for key, names in {
                            'full_ui': {n for n in FULL if n.startswith('browser-ui')},
                            'spot_ui': {n for n in SPOT if 'desktop' in n or 'touch' in n},
                            'full_rules': {n for n in FULL if 'campaign-rules' in n},
                            'spot_rules': {n for n in SPOT if 'python' in n or 'rust' in n},
                            'full_soak': {n for n in FULL if 'campaign-soak' in n},
                            'spot_soak': {n for n in SPOT if 'replay' in n}
                        }.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', action='store_true')
    args = parser.parse_args()
    evidence = HERE / f'{RUN}.json.gz'
    record = capture() if args.capture else json.loads(gzip.decompress(evidence.read_bytes()))
    summary = compare(record)
    if args.capture:
        evidence.write_bytes(gzip.compress(json.dumps(record, sort_keys=True).encode(), mtime=0))
    print(json.dumps(summary, indent=2))

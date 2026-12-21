"""Recompute independent CI timings and verify both executions offline."""
from datetime import datetime
import gzip
import json
import sys

from capture import HERE, HEAD, BRANCH

ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'tools/ci'))
import spot
from verified_web import validate_record

COMMON = {'scope', 'native-rules', 'source-and-browser', 'web-build', 'resupply-ui', 'wasm-parity'}
REPLAYS = {f'campaign-soak-replay ({era}, {seed}, {backend})'
           for era in ('early', 'middle', 'late') for seed in (3, 2026)
           for backend in (('rust', 'python') if era == 'middle' else ('both',))}
FULL_UI = {f'browser-ui ({d}-chromium, {n})' for d in spot.DEVICES for n in range(1, 5)}
FULL_RULES = {f'campaign-rules ({b}, {n})' for b in ('python', 'rust') for n in range(1, 7)}
SAMPLE_UI = {f'sample-ui ({lane})' for lane in spot.LANES if lane.split('-')[0] in spot.DEVICES}
SAMPLE_RULES = {f'sample-rules ({lane})' for lane in spot.LANES if lane.split('-')[0] in ('python', 'rust')}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sec(timestamp):
    return int(datetime.fromisoformat(timestamp.replace('Z', '+00:00')).timestamp())


def clocks(data, run_id, sample):
    run = data['run']
    require((run['databaseId'], run['attempt'], run['headSha'], run['headBranch'], run['event'],
             run['status'], run['conclusion']) ==
            (run_id, 1, HEAD, BRANCH, 'workflow_dispatch', 'completed', 'success'), 'Unpaired workflow')
    ui, rules, last = (SAMPLE_UI, SAMPLE_RULES, 'sample-report') if sample else (FULL_UI, FULL_RULES, 'gate')
    groups = dict(shared=COMMON, replays=REPLAYS | {'campaign-soak'}, ui=ui, rules=rules)
    tests = set.union(*groups.values())
    active = tests | {last}
    jobs = {j['name'].removeprefix('verify / '): j for j in run['jobs']}
    require(len(jobs) == len(run['jobs']) and {k for k, j in jobs.items() if j['conclusion'] != 'skipped'} == active,
            'Missing, duplicate or unexpected job')
    start = sec(run['createdAt'])
    end = sec(run['updatedAt'])
    for name in active:
        job = jobs[name]
        require(job['status'] == 'completed' and job['conclusion'] == 'success'
                and start <= sec(job['startedAt']) <= sec(job['completedAt']) <= end,
                'Bad result or clock for ' + name)

    def finish(name):
        return sec(jobs[name]['completedAt']) - start

    def cost(names):
        return sum(sec(jobs[k]['completedAt']) - sec(jobs[k]['startedAt']) for k in names)

    def duration(names):
        slowest = max(sorted(names), key=finish)
        return dict(ready_s=finish(slowest), last=slowest, runner_s=cost(names))

    require(sec(jobs[last]['startedAt']) >= start + max(map(finish, tests)), 'Final check started too soon')
    times = duration(tests)
    times.update(id=run_id, number=run['number'], workflow_s=end-start, final_ready_s=finish(last),
                 all_runner_s=cost(active), active_jobs=len(active),
                 first_start_s=min(sec(jobs[k]['startedAt']) for k in active)-start,
                 groups={group: duration(names) for group, names in groups.items()})
    times['ready_from_first_job_s'] = times['ready_s'] - times['first_start_s']
    if sample:
        times['ui_wait_after_build_s'] = {
            k: sec(jobs[k]['startedAt']) - start - finish('web-build') for k in sorted(ui)}
        for name in ui | rules:
            require([s['conclusion'] for s in jobs[name]['steps']
                     if s['name'] == 'Execute the frozen independent sample'] == ['success'], name)
    replay = data['merged']
    require((replay['head'], replay['run_id'], replay['run_attempt'], replay['execution_count'],
             replay['failures']) == (HEAD, run_id, 1, 8, []), 'Incomplete replay')
    require(sorted((r['case'], r['seed']) for r in replay['cases'] if r['parity'] is True) ==
            [(era, seed) for era in ('early', 'late', 'middle') for seed in (3, 2026)]
            and len(replay['cases']) == 6, 'Missing or duplicate replay case')
    return times


def selection_check(plan):
    before = json.loads((HERE / 'prior.json').read_bytes())
    for key in ('modules', 'browser', 'openings'):
        require(set(before['plan'][key]) <= set(plan[key]), 'Old selection lost for ' + key)
    history = before['history']
    modules = set(history['selected_modules'] + history['omitted_modules'])
    require(len(modules) == history['failing_modules'] and modules <= set(plan['modules']),
            'Prior failed module omitted')
    for case, opening in history['omitted_ui']:
        require(case in plan['browser'] and (opening is None or opening in plan['openings']),
                'Prior browser regression missing')
    return dict(historical_modules=len(modules), historical_ui=len(history['omitted_ui']),
                modules_per_backend=[len(plan['modules']), len(spot.campaign.load_registry()[0]['modules'])],
                cases_per_device=[len(plan['browser']),
                                  len(json.loads((ROOT / 'tools/browser-tests/cases.json').read_bytes())['cases'])],
                openings=[len(plan['openings']), len(list((ROOT / 'game/config/campaigns/scenarios').glob('*.json')))],
                replays=[6, 6])


def full_browser_check(full, plan):
    expected = sorted(r['id'] for r in json.loads((ROOT / 'tools/browser-tests/cases.json').read_bytes())['cases'])
    for device in spot.DEVICES:
        project = device + '-chromium'
        actual = []
        for shard in range(1, 5):
            report = full[f'{project}-shard-{shard}']
            require((report['commit'], report['project'], report['shard'], report['status']) ==
                    (HEAD, project, shard, 'passed'), 'Unpaired full browser results')
            for row in report['cases']:
                require(row['project'] == project and
                        [(x['retry'], x['status']) for x in row['attempts']] == [(0, 'passed')],
                        'Full browser failure, skipped case or retry')
                actual.append(row['id'])
        require(sorted(actual) == expected and set(plan['browser']) <= set(actual),
                'Incomplete or duplicate full device coverage')


def compare(sample, full, sample_id, full_id):
    trial = clocks(sample, sample_id, True)
    control = clocks(full, full_id, False)
    first, second = sorted([sample['run'], full['run']], key=lambda run: sec(run['createdAt']))
    require(sec(first['updatedAt']) <= sec(second['createdAt']), 'Runs overlap')
    require(json.dumps(sample['merged']['cases'], sort_keys=True, allow_nan=False) ==
            json.dumps(full['merged']['cases'], sort_keys=True, allow_nan=False), 'Replay outcomes differ')
    record = validate_record(full['verified-candidate'], head=HEAD, run_id=full_id, attempt=1)
    plan = spot.selection(929)
    full_browser_check(full, plan)
    # clocks() already rejects any missing or failed matrix member.
    jobs = {}
    for job in sample['run']['jobs']:
        group = job['name'].removeprefix('verify / ').split(' (')[0]
        if group in spot.REQUIRED_JOBS:
            jobs[group] = dict(result=job['conclusion'])
    verified = spot.verify([sample[lane] for lane in spot.LANES], plan, jobs,
                           dict(schema='independent-v1', head=HEAD, run=str(sample_id), attempt='1'),
                           record['content_sha256'])
    require(verified == sample['sample-summary'], 'Sample receipts or web content differ')
    changes = {}
    for key in ('ready_s', 'runner_s', 'ready_from_first_job_s', 'final_ready_s', 'workflow_s', 'all_runner_s'):
        delta = control[key] - trial[key]
        changes[key] = dict(saved_s=delta, reduction_pct=round(100*delta/control[key], 2))
    return dict(head=HEAD, content_sha256=record['content_sha256'], sample=trial, full=control,
                order='sample-first' if first['databaseId'] == sample_id else 'full-first',
                coverage=selection_check(plan), reductions=changes, comparable_green=True,
                identical_replays=True, full_failures=0, miss_rate=None,
                targets_met={k: 100*trial[k] <= (100-target)*control[k]
                             for k, target in [('ready_s', 45), ('runner_s', 40)]})


def load(run_id):
    return json.loads(gzip.decompress((HERE / f'{run_id}.json.gz').read_bytes()))


if __name__ == '__main__':
    ids = [int(i) for i in sys.argv[1:]]
    if len(ids) != 2:
        sys.exit('Expected two run IDs, sample first')
    print(json.dumps(compare(load(ids[0]), load(ids[1]), *ids), indent=2, sort_keys=True))

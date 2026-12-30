"""Read-only CI pilot. Never generates an acceptance plan or a release receipt."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import time

import run_campaign_tests as campaign

ROOT = campaign.ROOT
OUT = ROOT / 'build/spot'
PROFILE = Path(__file__).with_name('spot-profile.json')
DEVICES = ('desktop', 'touch')
LANES = tuple(f'{device}-{n}' for device in DEVICES for n in (1, 2, 3)) + tuple(
    f'{backend}-{n}' for backend in campaign.BACKENDS for n in (1, 2))
REQUIRED_JOBS = {'scope', 'native-rules', 'web-build', 'wasm-parity', 'resupply-ui',
                 'source-and-browser', 'campaign-soak', 'sample-ui', 'sample-rules'}
OPENINGS = ('184-02', '190-01', '208-10', '217-07', '227-02', '263-05')
BROWSER = """title-cover recovery-title boot-retry first-session-guide dialogs-save stale-api
opening-catalog-first opening-catalog-second world-campaign map-navigation map-people
person-encyclopedia command-books battle-layout battle-movement march-grain public-granary
transport-coordination road-relief observer-speed""".split()
RULES = """save_transfer march_core browser_runtime json_boundary message_locales cloud_config
army_ration_budget grain_economy public_granary refugees battle_supply transport_safety
city_development march_supply world_campaign""".split()


def rotate(items, count, rotation):
    """Cycle without replacement across consecutive rotations."""
    if rotation < 0 or not 0 < count <= len(items):
        raise ValueError('Invalid rotation or sample size')
    start = (rotation * count) % len(items)
    return (items[start:] + items[:start])[:count]


def sample(pool, fixed, count, rotation):
    missing = fixed - pool
    if missing:
        raise ValueError(f'Unregistered mandatory checks: {sorted(missing)}')
    return sorted(fixed.union(rotate(sorted(pool - fixed), count, rotation)))


def selection(rotation):
    profile = json.loads(PROFILE.read_text())
    # A shallow checkout contains the trees themselves. A changed workload
    # requires a fresh impact review before reporting another paired trial.
    for path, expected in profile['trees'].items():
        actual = subprocess.check_output(['git', 'rev-parse', 'HEAD:' + path], cwd=ROOT, text=True).strip()
        if actual != expected:
            raise ValueError('Unreviewed workload: ' + path)
    registry, _ = campaign.load_registry()
    modules = registry['modules']
    fixed = {name for name, row in modules.items() if row['tier'] in ('global', 'compatibility')}
    fixed.update(f'tests/test_remake_{name}.py' for name in RULES + profile['rules'])
    rows = json.loads((ROOT / 'tools/browser-tests/cases.json').read_text())['cases']
    openings = {'mainland' + date for date in OPENINGS + tuple(profile['openings'])}
    # Union after rotating so a mandatory addition never displaces a prior case.
    modules = set(sample(set(modules), fixed, 8, rotation))
    modules.update(f'tests/test_remake_{name}.py' for name in profile['regression_rules'])
    browser = set(sample({row['id'] for row in rows}, set(BROWSER + profile['browser']), 5, rotation))
    browser.update(profile['regression_browser'])
    if not modules <= registry['modules'].keys() or not browser <= {r['id'] for r in rows}:
        raise ValueError('Unregistered historical regression')
    return dict(rotation=rotation, profile_sha256=hashlib.sha256(PROFILE.read_bytes()).hexdigest(),
                weights_sha256=hashlib.sha256(PROFILE.with_name('spot-weights.json').read_bytes()).hexdigest(),
                modules=sorted(modules), browser=sorted(browser), openings=sorted(openings))


def rules_bin(lane, plan):
    backend, shard = lane.split('-')
    paths = [ROOT / name for name in plan['modules']]
    return campaign.partition_modules(paths, 2, durations=campaign.load_durations(backend))[int(shard)-1]


def run_rules(lane, plan):
    backend = lane.split('-')[0]
    os.environ['MARCH_CORE_BACKEND'] = backend
    groups = campaign.partition_modules(rules_bin(lane, plan), 2, durations=campaign.load_durations(backend))
    result = campaign.run_groups(groups)
    return dict(tests=sum(w['cases'] for w in result['workers']),
                module_ms=result['module_ms'], passed=result['passed'])


def run_browser(lane, plan):
    device, shard = lane.split('-')
    project = device + '-chromium'
    # Scope restricts the two real opening loops. The explicit grep independently
    # selects UI cases, including fixed scenarios outside those opening loops.
    env = dict(os.environ, BROWSER_PROJECT=project, BROWSER_SHARD=shard,
               TK2_TEST_PLAN=str(OUT / 'openings.json'))
    args = ['node', 'tools/ci/spot-browser.cjs', project, shard]
    result = subprocess.run(args, input=json.dumps(plan), text=True, cwd=ROOT, env=env)
    report = json.loads((ROOT / 'build/browser-timings' / f'{project}-shard-{shard}.json').read_text())
    expected = json.loads((OUT / 'bin.json').read_text())
    rows = report['cases']
    if (report['commit'] != os.environ.get('GITHUB_SHA') or report['project'] != project
            or report['shard'] != int(shard) or sorted(r['id'] for r in rows) != sorted(expected)):
        raise ValueError('Incomplete browser sample or wrong build')
    failed = [r['id'] for r in rows if [a['status'] for a in r['attempts']] != ['passed']]
    return dict(ids=expected, failed=failed, case_ms={r['id']: r['duration_ms'] for r in rows},
                passed=not failed and report['status'] == 'passed'
                and result.returncode == 0)


def identity():
    return dict(schema='independent-v1', head=os.environ['GITHUB_SHA'],
                run=os.environ['GITHUB_RUN_ID'], attempt=os.environ['GITHUB_RUN_ATTEMPT'])


def verify(records, plan, jobs, expected, content):
    if set(jobs) != REQUIRED_JOBS or any(job['result'] != 'success' for job in jobs.values()):
        raise ValueError('Required sample job did not succeed')
    if not re.fullmatch('[0-9a-f]{64}', content) or sorted(r['lane'] for r in records) != sorted(LANES):
        raise ValueError('Invalid build, missing or duplicate sample job')
    devices = {key: [] for key in DEVICES}
    for row in records:
        lane, result = row['lane'], row['result']
        if (any(row[key] != value for key, value in expected.items()) or row['plan'] != plan
                or result['passed'] is not True):
            raise ValueError('Unpaired or failed lane ' + lane)
        kind = lane.split('-')[0]
        if kind in devices:
            if result['failed'] or sorted(result['case_ms']) != sorted(result['ids']):
                raise ValueError('Invalid browser results')
            devices[kind].extend(result['ids'])
        else:
            required = [path.relative_to(ROOT).as_posix() for path in rules_bin(lane, plan)]
            if result['tests'] < 1 or sorted(result['module_ms']) != sorted(required):
                raise ValueError('Incomplete rules sample')
    if any(sorted(ids) != plan['browser'] for ids in devices.values()):
        raise ValueError('Incorrect browser coverage')
    return dict(**expected, content_sha256=content, plan=plan,
                results={row['lane']: row['result'] for row in records})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lane', choices=(*LANES, 'plan', 'verify'))
    parser.add_argument('--rotation', type=int, default=int(os.getenv('GITHUB_RUN_NUMBER', 0)))
    args = parser.parse_args()
    plan = selection(args.rotation)
    lane = args.lane
    if lane == 'plan':
        print(json.dumps(plan, indent=2))
        return 0
    if lane == 'verify':
        records = [json.loads(path.read_text()) for path in sorted((ROOT / 'build/sample-inputs').rglob('*.json'))]
        summary = verify(records, plan, json.loads(os.environ['JOB_RESULTS']), identity(), os.environ['CONTENT_SHA'])
        (ROOT / 'build/sample-summary.json').write_text(json.dumps(summary, indent=2) + '\n')
        print('Independent sample verified. Full verification still required for release.')
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    runner = run_browser if lane.split('-')[0] in DEVICES else run_rules
    result = runner(lane, plan)
    record = dict(**identity(), lane=lane, plan=plan, result=result, seconds=round(time.monotonic()-start, 3))
    (OUT / f'{lane}.json').write_text(json.dumps(record, indent=2) + '\n')
    print(lane, result['passed'], record['seconds'], flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())

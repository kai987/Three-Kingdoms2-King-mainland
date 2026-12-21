"""Read-only CI pilot. Never generates an acceptance plan or a release receipt."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import run_campaign_tests as campaign

ROOT = campaign.ROOT
OUT = ROOT / 'build/spot'
PROFILE = Path(__file__).with_name('spot-profile.json')
LANES = ('desktop-1', 'desktop-2', 'touch-1', 'touch-2',
         'python', 'rust', 'replay-1', 'replay-2')
OPENINGS = ('184-02', '190-01', '208-10', '217-07', '227-02', '263-05')
BROWSER = """title-cover recovery-title boot-retry first-session-guide dialogs-save stale-api
opening-catalog-first opening-catalog-second world-campaign map-navigation map-people
person-encyclopedia command-books battle-layout battle-movement march-grain public-granary
transport-coordination road-relief observer-speed""".split()
RULES = """save_transfer march_core browser_runtime json_boundary message_locales cloud_config
army_ration_budget grain_economy public_granary refugees battle_supply transport_safety
city_development march_supply world_campaign""".split()
REPLAYS = (('early', 3), ('late', 2026), ('middle', 3), ('early', 2026),
           ('late', 3), ('middle', 2026))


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
    return dict(rotation=rotation, profile_sha256=hashlib.sha256(PROFILE.read_bytes()).hexdigest(),
                modules=sample(set(modules), fixed, 8, rotation),
                browser=sample({row['id'] for row in rows}, set(BROWSER + profile['browser']), 5, rotation),
                openings=sorted(openings), replays=rotate(REPLAYS, 2, rotation))


def run_rules(backend, plan):
    os.environ['MARCH_CORE_BACKEND'] = backend
    paths = [ROOT / name for name in plan['modules']]
    groups = campaign.partition_modules(paths, 2, durations=campaign.load_durations(backend))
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
    return dict(ids=expected, failed=failed, passed=not failed and report['status'] == 'passed'
                and result.returncode == 0)


def run_replay(lane, plan):
    case, seed = plan['replays'][int(lane[-1]) - 1]
    output = ROOT / 'build/spot-replay.json'
    result = subprocess.run([sys.executable, '-B', 'tools/campaign-soak/run.py',
                             '--case', case, '--seeds', str(seed), '--backends', 'python', 'rust',
                             '--output', str(output), '--progress'], cwd=ROOT)
    data = json.loads(output.read_text())
    if result.returncode or data['failures']:
        return dict(case=case, seed=seed, passed=False)
    row, = data['cases']
    return dict(case=case, seed=seed, passed=(row['case'] == case and row['seed'] == seed
                and row['backends'] == ['python', 'rust'] and row['parity'] is True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lane', choices=(*LANES, 'plan'))
    parser.add_argument('--rotation', type=int, default=int(os.getenv('GITHUB_RUN_NUMBER', 0)))
    args = parser.parse_args()
    plan = selection(args.rotation)
    lane = args.lane
    if lane == 'plan':
        print(json.dumps(plan, indent=2))
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    runner = run_rules if lane in campaign.BACKENDS else run_replay if lane.startswith('replay-') else run_browser
    result = runner(lane, plan)
    record = dict(schema='spot-v1', lane=lane, plan=plan, result=result, seconds=round(time.monotonic()-start, 3),
                  head=os.getenv('GITHUB_SHA'), run=os.getenv('GITHUB_RUN_ID'), attempt=os.getenv('GITHUB_RUN_ATTEMPT'))
    (OUT / f'{lane}.json').write_text(json.dumps(record, indent=2) + '\n')
    print(lane, result['passed'], record['seconds'], flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())

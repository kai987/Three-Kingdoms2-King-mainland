"""Replay only matrix service demand. Actual checks include runner and queue noise."""
import gzip
import heapq
import json
from pathlib import Path
import sys


def lanes(seconds, count):
    free = [0] * count
    for value in seconds:
        heapq.heapreplace(free, free[0] + value)
    return max(free)


def report(path):
    run = json.loads(gzip.decompress(path.read_bytes()))['workflow']
    times = {j['job'].removeprefix('verify / '): j['elapsed'] for j in run['jobs']}
    build = next(j for j in run['jobs'] if j['group'] == 'web-build')
    finished = build['start_after_workflow'] + build['elapsed']
    browser = [j for j in run['jobs'] if j['group'] == 'browser-ui']
    assert len(browser) == 8
    delay = max(j['start_after_workflow'] - finished for j in browser)
    print(run['sha'], 'wall', run['workflow_elapsed'], 'jobs', run['successful_job_seconds'],
          'max browser start after build', delay, 'last', run['last_gate_prerequisite'])
    for group in ['campaign-rules', 'campaign-soak-replay', 'browser-ui']:
        rows = [j for j in run['jobs'] if j['group'] == group]
        print(group, 'last finish', max(j['start_after_workflow']+j['elapsed'] for j in rows))
    waves = ['rust, 2','rust, 4','rust, 1','rust, 3','python, 1','python, 3',
             'python, 2','python, 4','rust, 5','python, 5','rust, 6','python, 6']
    demand = [times['campaign-rules (' + k + ')'] for k in waves]
    print('rules before, limited, rejected reorder', lanes(demand, 8), lanes(demand, 7), end=' ')
    demand[5], demand[7] = demand[7], demand[5]
    print(lanes(demand, 7))
    replay = [times[f'campaign-soak-replay ({case}, {seed}, {backend})']
              for case in ('early', 'middle', 'late') for seed in (3, 2026)
              for backend in (('python', 'rust') if case == 'middle' else ('both',))]
    print('replay before, limited', lanes(replay, 4), lanes(replay, 3))
    print('browser start target', delay <= 60, 'wall target', run['workflow_elapsed'] < 1087)


for path in sys.argv[1:]:
    report(Path(path))

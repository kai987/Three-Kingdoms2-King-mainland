"""Rebuild the two checked-in timing profiles from matching, passing runs."""
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT/'tools/ci'))
from calibrate_campaign_shards import read, baseline

runs = [read(HERE/f'{number}.json.gz') for number in (50642610930, 50649189043)]
for run in runs:
    assert run['workflow']['conclusion'] == 'success'
    assert all(r['passed'] for shards in run['campaign'].values() for r in shards)
    assert run['browser']['executions'] == 168
    assert len(run['browser']['cases']) == 168
    assert all(row['attempts'][-1]['status'] == 'passed' for row in run['browser']['cases'])
campaign = baseline(runs)
browser = dict(schema='tk2-browser-duration-baseline-v1', source={}, default_duration_ms=120000, projects={})
for device in ('desktop-chromium', 'touch-chromium'):
    timings = [{c['id']:c['duration_ms'] for c in run['browser']['cases'] if c['project']==device}
               for run in runs]
    assert len(timings[0]) == 84 and timings[0].keys() == timings[1].keys()
    browser['projects'][device] = {k:round(median(t[k] for t in timings)) for k in sorted(timings[0])}
    browser['source'][device] = dict(run_ids=[r['run_id'] for r in runs],
        commits=[r['workflow']['sha'] for r in runs],
        basis='Per-device median of 84 matched cases in two successful full runs.')
for name, data in [('tools/browser-tests/case-durations.json', browser), ('tools/ci/campaign-durations.json', campaign)]:
    expected = json.dumps(data, indent=2) + '\n'
    path = ROOT/name
    if sys.argv[1:] == ['--write']:
        path.write_text(expected)
    else:
        assert path.read_text() == expected, name
    print(name, 'OK')

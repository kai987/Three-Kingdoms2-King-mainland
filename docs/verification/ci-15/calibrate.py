"""Rebuild the two committed scheduling baselines from pre-study receipts."""
import json
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, 'tools/ci')
from calibrate_campaign_shards import baseline

root = Path(__file__).resolve().parent / 'calibration'
ids = [52146076593, 52148414448, 52155593233, 52542079556]
samples = []
for rid in ids:
    def read(key):
        return json.loads((root / str(rid) / (key+'.json')).read_text())
    assert read('jobs')['conclusion'] == 'success'
    rows = {b: [read(f'{b}-{s}') for s in range(1, 7)] for b in ('python','rust')}
    for b, shards in rows.items():
        assert all(r['passed'] and r['backend']==b and sorted(r['files'])==sorted(r['module_ms']) for r in shards)
        inventory = [name for r in shards for name in r['files']]
        assert len(inventory)==len(set(inventory))==shards[0]['all_file_count']
    browser = read('browser')
    assert browser['executions']==172 and all([a['status'] for a in r['attempts']]==['passed'] for r in browser['cases'])
    samples.append(dict(run_id=rid, campaign=rows, browser=browser))

def check(name, doc):
    raw = (json.dumps(doc, indent=2)+'\n').encode()
    if sys.argv[1:]==['--write']:
        Path(name).write_bytes(raw)
    assert Path(name).read_bytes()==raw, name

check('tools/ci/campaign-durations.json',baseline(samples, latest_inventory=True))
serial = {'facilities', 'command-books', 'order-confirmation-allocation'}
output = dict(schema='tk2-browser-duration-baseline-v1', source={}, default_duration_ms=120000, projects={})
for device in ['desktop-chromium','touch-chromium']:
    series = []
    for sample in samples:
        rows = [r for r in sample['browser']['cases'] if r['project']==device]
        assert len(rows)==len(set(r['id'] for r in rows))==86
        series.append({(r['id'],r['title']):r['duration_ms']*
                       (1.25 if r['shard']==5 and r['id'] not in serial else 1) for r in rows})
    assert all(row.keys()==series[0].keys() for row in series)
    output['source'][device] = dict(run_ids=ids, commits=[r['browser']['commit'] for r in samples],
        basis='Median of four full runs. Normalize ordinary serial-bin samples to parallel costs before scheduling.')
    output['projects'][device] = {k[0]:int(median(s[k] for s in series)+0.5) for k in sorted(series[0])}
check('tools/browser-tests/full-case-durations.json',output)

"""Recreate the browser planning weights from three complete pre-experiment runs."""
import json
from pathlib import Path
from statistics import median

root = Path(__file__).parent
ids = [52083135956, 52085255147, 52092209648]
runs = [json.loads((root / str(i) / 'browser.json').read_text()) for i in ids]
devices = ['desktop-chromium', 'touch-chromium']
serial = {'facilities', 'command-books', 'order-confirmation-allocation'}
output = dict(schema='tk2-browser-duration-baseline-v1', source={}, default_duration_ms=120000, projects={})
for device in devices:
    samples = []
    for run in runs:
        rows = [r for r in run['cases'] if r['project'] == device]
        assert len(rows) == len(set(r['id'] for r in rows)) == 86
        assert all([a['status'] for a in r['attempts']] == ['passed'] for r in rows)
        # Undo the planner's 0.8 factor before it computes single-worker costs.
        samples.append({(r['id'], r['title']):r['duration_ms'] *
                        (1.25 if r['shard'] == 5 and r['id'] not in serial else 1) for r in rows})
    assert samples[0].keys() == samples[1].keys() == samples[2].keys()
    output['source'][device] = dict(run_ids=ids, commits=[r['commit'] for r in runs],
        basis='Median of three full runs. Normalize ordinary serial-bin samples to parallel costs before scheduling.')
    output['projects'][device] = {k[0]:int(median(s[k] for s in samples)+0.5) for k in sorted(samples[0])}
print(json.dumps(output, indent=2))

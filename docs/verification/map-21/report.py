"""Validate turn pairings and the archived Map 2.1 geometry checks."""
from collections import defaultdict
import json
from pathlib import Path
from statistics import mean, median
import sys

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
versions = json.loads((root / 'versions.json').read_text())
slots = [(date, 'observer', turn) for date in ['190-01', '194-06'] for turn in [1, 2, 3]]
slots.append(('190-01', 'ma_teng', 1))
browsers, inputs, saves = set(), defaultdict(set), defaultdict(set)
samples = defaultdict(list)
metrics = ['ms', 'map', 'request', 'visible']
tags = ['base', 'realms']
for run, order in enumerate([tags, tags[::-1], tags], 1):
    rows = [json.loads(s) for s in (root / f'run-{run}.jsonl').read_text().splitlines()]
    expected = [(t, n == 0, *slot) for t in order for n, slot in enumerate([slots[0], *slots])]
    assert [(r['tag'], r['warm'], r['name'], r['seat'], r['turn']) for r in rows] == expected
    for row in rows:
        tag = row['tag']
        slot = row['name'], row['seat'], row['turn']
        assert row['build'] == versions[tag]['commit']
        assert row['content'] == versions[tag]['content_sha256']
        assert row['phase'] == 'city' and row['version'] == 12
        assert row['input'] and row['checksum']
        browsers.add(row['browser'])
        inputs[slot[:2]].add(row['input'])
        saves[slot].add(row['checksum'])
        if not row['warm']:
            for metric in metrics:
                assert row[metric] >= 0
                samples[tag, slot, metric].append(row[metric])
assert len(browsers) == 1
assert all(len(v) == 1 for group in (inputs, saves) for v in group.values())
print('21 timed pairs, 3 warm-up pairs excluded, no missing or divergent checksums')
coverage = [json.loads(s) for s in (root / 'coverage.jsonl').read_text().splitlines()]
assert len({r['scenario'] for r in coverage}) == len(coverage) == 29
assert all(r['sea'] == 82854 and r['coastal'] in ([], ['chengyang']) for r in coverage)
print('scenarios', len(coverage), 'active sites', sum(r['sites'] for r in coverage),
      'land partitions', len({r['regions'] for r in coverage}))
draws = [json.loads(s) for s in (root / 'first-draw.jsonl').read_text().splitlines()]
assert [r['phase'] for r in draws] == ['first', 'repeat', 'repeat']
assert all(r['sites'] == 129 and r['seats'] == 29 and len(r['elapsed']) == 1
           and r['elapsed'][0] >= 0 for r in draws)
print('realm paint (ms)', [round(r['elapsed'][0], 1) for r in draws])
passed = True
for group, selection in [('observer', slots[:6]), ('player', slots[6:])]:
    durations = []
    for tag in tags:
        by_slot = {m: [median(samples[tag, s, m]) for s in selection] for m in metrics}
        durations.append(mean(by_slot['ms']))
        print(group, tag, {m: round(mean(v), 2) for m, v in by_slot.items()},
              'turns', [round(x, 1) for x in by_slot['ms']])
    delta = 100 * (durations[1] / durations[0] - 1)
    print(group, f'{delta:+.2f}%')
    passed &= delta <= 3
if not passed:
    raise SystemExit('3% turn budget exceeded')

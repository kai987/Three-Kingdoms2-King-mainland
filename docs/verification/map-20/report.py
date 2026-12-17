"""Check the Map 2.0 comparison and calculate per-slot medians from raw measurements."""
from collections import defaultdict
import json
from pathlib import Path
from statistics import mean, median
import sys

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
slots = [(scenario, 'observer', i) for scenario in ('190-01', '194-06') for i in (1, 2, 3)]
slots.append(('190-01', 'ma_teng', 1))
tags = ('base', 'topics')
measures = ('ms', 'request', 'map', 'visible')
values = defaultdict(list)
states, inputs, builds = defaultdict(set), defaultdict(set), defaultdict(set)
for n, order in enumerate((tags, tags[::-1], tags), 1):
    rows = [json.loads(line) for line in (root / f'run-{n}.jsonl').read_text().splitlines()]
    expected = [(tag, i == 0, *slot) for tag in order for i, slot in enumerate([slots[0], *slots])]
    assert [(r['tag'], r['warm'], r['name'], r['seat'], r['turn']) for r in rows] == expected
    for r in rows:
        slot = r['name'], r['seat'], r['turn']
        tag = r['tag']
        assert r['version'] == 12 and r['phase'] == 'city' and r['input'] and r['checksum']
        states[slot].add(r['checksum'])
        inputs[slot[:2]].add(r['input'])
        builds[tag].add((r['build'], r['content'], r['browser']))
        if not r['warm']:
            for metric in measures:
                assert r[metric] >= 0
                values[tag, slot, metric].append(r[metric])
assert all(len(v) == 1 for group in (states, inputs, builds) for v in group.values())
assert len({next(iter(builds[tag]))[2] for tag in tags}) == 1
assert next(iter(builds['base']))[0] == '29f5854cb8bde02ee65c634e8a9394a69314db9a'
assert next(iter(builds['topics']))[0] in {
    '29682642ec2eb733a7d7a89eca33b8677981a3c0',
    '42f3f99414944ca03b260055c9dd7ece6a4e16fe',
}
print('21 matched timed pairs, 3 warm pairs excluded, 0 unmatched, 0 save checksum differences')
passed = True
for seat, subset in [('observer', slots[:6]), ('player', slots[6:])]:
    times = {}
    for tag in tags:
        summary = {m: mean(median(values[tag, slot, m]) for slot in subset) for m in measures}
        times[tag] = summary['ms']
        print(seat, tag, {m: round(t, 2) for m, t in summary.items()})
        print('turns', [round(median(values[tag, slot, 'ms']), 1) for slot in subset])
    delta = 100 * (times['topics'] / times['base'] - 1)
    print(seat, f'{delta:+.2f}%')
    passed &= delta <= 3
layouts = (root / 'layout.txt').read_text().splitlines()
assert len(layouts) == 6
for row, expected in zip(layouts[1::2], ('realm', 'people', 'grain')):
    topic, raw = row.split(' ', 1)
    attempts = json.loads(raw)
    assert topic == expected and [a[0] for a in attempts] == ['anding', 'wuwei', 'nanan', 'wuwei']
    counts = [len(a[2]) for a in attempts]
    print(topic, 'label layout passes per selection', counts)
    if next(iter(builds['topics']))[0] == '42f3f99414944ca03b260055c9dd7ece6a4e16fe':
        assert counts == [1] * 4
if not passed:
    raise SystemExit('Above 3% elapsed-time budget in at least one group')

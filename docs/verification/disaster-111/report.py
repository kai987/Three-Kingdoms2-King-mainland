"""Recompute the Disaster 1.11 release comparison from raw Chromium logs."""
from collections import defaultdict
import json
from pathlib import Path
import statistics as st
import sys

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
TAGS = dict(main=0, off=0, before=12, newoff=0, optimized=12)
SLOTS = [('190-01', 'observer', i) for i in range(1, 4)] + [
    ('194-06', 'observer', i) for i in range(1, 4)] + [('190-01', 'ma_teng', 1)]
metrics = defaultdict(list)
checks, sources, builds = defaultdict(set), defaultdict(set), defaultdict(set)
for run in range(1, 4):
    rows = [json.loads(line) for line in (ROOT / f'final-{run}.jsonl').read_text().splitlines()]
    for tag, version in TAGS.items():
        batch = [r for r in rows if r['tag'] == tag]
        assert [(r['name'], r['seat'], r['turn']) for r in batch] == [SLOTS[0], *SLOTS]
        assert [r['warm'] for r in batch] == [True] + [False]*len(SLOTS)
        for r in batch:
            slot = (r['name'], r['seat'], r['turn'])
            assert r['version'] == version and r['checksum'] and r['phase'] == 'city'
            sources[version, *slot[:2]].add(r['input'])
            checks[version, slot].add(r['checksum'])
            builds[tag].add((r['build'], r['content'], r['browser']))
            if not r['warm']:
                for key in ('ms', 'request', 'map', 'visible'):
                    metrics[tag, slot, key].append(r[key])
    assert len(rows) == len(TAGS)*(1+len(SLOTS))
assert all(len(values) == 1 for group in (checks, sources, builds) for values in group.values())
assert builds['off'] == builds['before'] and builds['newoff'] == builds['optimized']
native = [json.loads(line) for line in (ROOT / 'original-states.jsonl').read_text().splitlines()]
assert (ROOT / 'original-states.jsonl').read_bytes() == (ROOT / 'final-states.jsonl').read_bytes()
assert [(r['version'], r['scenario'], r['seat'], r['turn']) for r in native] == [
    (v, *slot) for v in (0, 12) for slot in SLOTS]
for r in native:
    assert checks[r['version'], (r['scenario'], r['seat'], r['turn'])] == {r['checksum']}
print('14 matched native view/save/RNG pairs, identical browser and native save checksums')
print('105 timed, 15 warm, 0 unmatched, 0 state mismatches')
for seat, slots in [('observer', SLOTS[:6]), ('player', SLOTS[6:])]:
    results = {}
    for tag in TAGS:
        def median_values(key):
            return [st.median(metrics[tag, s, key]) for s in slots]
        values = [st.mean(median_values(k)) for k in ('ms', 'request', 'map', 'visible')]
        results[tag] = values[0]
        print(seat, tag, 'ms request map visible:', *[round(x, 1) for x in values],
              'turns:', *[round(x, 1) for x in median_values('ms')])
    for a, b in [('main', 'off'), ('main', 'before'), ('off', 'newoff'),
                 ('before', 'optimized'), ('main', 'newoff'), ('main', 'optimized'), ('newoff', 'optimized')]:
        print(seat, a, '->', b, f'{100*(results[b]/results[a]-1):+.1f}%')
    assert results['newoff'] <= 1.05*results['main']
    if seat == 'observer':
        assert results['optimized'] <= 0.95*results['before']

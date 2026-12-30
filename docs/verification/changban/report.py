"""Validate every command, game snapshot and RNG, then compare paired runs."""
import json
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
runs = {}
for tag in ('A1', 'B1', 'B2', 'A2', 'A3', 'B3'):
    rows = [json.loads(s) for s in (root / (tag + '.jsonl')).read_text().splitlines()]
    assert len(rows) == 20 and [r['turn'] for r in rows] == [1, 2, 3, 4] * 5
    runs[tag] = rows
    for i, (a, b) in enumerate(zip(runs['A1'], rows)):
        for k in set(a) | set(b):
            if k not in ('wall_ns', 'cpu_ns') and a[k] != b[k]:
                raise ValueError((tag, i, k, a['case'], a['turn']))
cases = list(dict.fromkeys(r['case'] for r in runs['A1']))
assert len(cases) == 5
print('60/60 matched turn pairs, %d command view pairs' % (3*sum(len(r['views']) for r in runs['A1'])))
for metric in ('wall_ns', 'cpu_ns'):
    print(metric, 'ms/turn (A1 A2 A3 | B1 B2 B3), median A -> B, reduction')
    for title, group in [(case, [case]) for case in cases] + [('player', cases[:2]), ('observer', cases[2:]), ('all', cases)]:
        def sample(tag):
            return sum(r[metric] for r in runs[tag] if r['case'] in group) / (4 * len(group) * 1e6)
        a, b = ([sample(t + str(i)) for i in (1, 2, 3)] for t in 'AB')
        print(title, *(round(v, 2) for v in a), '|', *(round(v, 2) for v in b),
              '%.2f -> %.2f (%.2f%%)' % (median(a), median(b), 100*(1 - median(b)/median(a))))
    if metric == 'wall_ns':
        assert median(b) <= .97 * median(a), 'less than 3% reduction'

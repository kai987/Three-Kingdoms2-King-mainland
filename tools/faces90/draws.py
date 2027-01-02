"""Report changes in visible directions without changing stored draw tables."""
from collections import Counter
import json
import sys

from install import GAME, OUT, SUBJECTS, write
from remake.local_portrait_data import WEIGHTS

sys.path.insert(0, 'tools/turn25')
import scan

poses = json.loads((OUT/'angles.json').read_text())
previous = {t['k']: poses[t['key']]['before'] for t in SUBJECTS}


def category(x, y):
    if abs(x) < 10:
        return 'front'
    return ('left' if x < 0 else 'right') + ('Up' if y >= 10 else '')


def record(counts, key, path, mirror=False, weight=1):
    x, y, sha = scan.score(path, mirror=mirror)
    old = previous.get(key, dict(yaw=x, pitch=y))
    counts['before'][category(old['yaw'], old['pitch'])] += weight
    counts['after'][category(x, y)] += weight


def distribution():
    officers = dict(before=Counter(), after=Counter())
    for key, (path, mirror) in scan.groups().items():
        record(officers, key, path, mirror)
    report = dict(officers=officers)
    for gender, name in enumerate(('male', 'female')):
        rows = dict(before=Counter(), after=Counter())
        for group, slots in WEIGHTS.items():
            assert sum(w for slot,w in slots[gender]) == 10000
            for slot, weight in slots[gender]:
                key = f'local-{group}-{slot}'
                record(rows, key, GAME/'assets/frontier/bust'/(key+'.webp'), weight=weight)
        report[name] = rows
    for data in report.values():
        for version, counts in data.items():
            total = sum(counts.values())
            data[version] = {k:round(100*n/total, 5) for k,n in sorted(counts.items())}
            data[version]['total'] = total
    write(OUT/'draws.json', report)


if __name__ == '__main__':
    try:
        distribution()
    finally:
        scan.model.detector.close()

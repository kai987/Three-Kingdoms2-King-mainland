"""Recompute the paired acceptance summary, using the recorded raw samples."""
from collections import Counter
from pathlib import Path
import json
from statistics import mean, median

DATA = Path(__file__).resolve().parents[2] / 'docs/verification/map-516'
VERSIONS = ('base', 'new')
SCENES = ('208-10', '190-01', '235-01')


def samples(name):
    return [json.loads(line) for line in (DATA / (name + '.jsonl')).read_text().splitlines()]


def summary(pair):
    a, b = pair
    return [round(a, 2), round(b, 2), round((1 - b / a) * 100, 2)]


def turns(name, fields, unit, scale):
    rows = samples(name)
    keyed = {(r['version'], r['run'], r['scenario'], r['turn']): r for r in rows}
    assert len(rows) == len(keyed) == 54
    for run in range(3):
        for scene in SCENES:
            for turn in (range(2, 5) if name == "turns" else range(1, 4)):
                a, b = (keyed[v, run, scene, turn] for v in VERSIONS)
                for field in fields:
                    assert a[field] == b[field], (name, run, scene, turn, field)
    for scene in (*SCENES, 'all'):
        result = summary([median(mean(r[unit] / scale for r in rows if r['version'] == v
                                and r['run'] == i and scene in (r['scenario'], 'all'))
                                for i in range(3)) for v in VERSIONS])
        print(name, scene, *result)
        if scene == 'all':
            assert result[2] >= 5


def previews():
    pairs = [json.loads((DATA / (v + '-selection.json')).read_text()) for v in VERSIONS]
    assert all(len(rows) == 12 for rows in pairs)
    for a, b in zip(*pairs):
        for key in ('id', 'full', 'faction', 'sha'):
            assert a[key] == b[key], (a['id'], key)
        assert len(a['map']) == len(b['map']) == 1
        assert b['feedback']
    for full in (False, True):
        for label in ('dispatch', 'map', 'done'):
            series = [[r[label][0] if label == 'map' else r[label] for r in rows
                       if r['full'] == full] for rows in pairs]
            assert all(len(rows) == 6 for rows in series)
            result = summary(list(map(median, series)))
            print('full' if full else 'core', label, *result)
            assert result[2] > 0
            if label == 'done':
                print('  first two', *summary([median(s[:2]) for s in series]))
                print('  repeated three', *summary([median(s[3:]) for s in series]))


def counts():
    rows = samples('counts')
    expected = {(v, s, i) for v in VERSIONS for s in SCENES for i in range(1, 4)}
    assert len(rows) == len(expected)
    by_version = {v: Counter() for v in VERSIONS}
    for row in rows:
        expected.remove((row['version'], row['scenario'], row['turn']))
        by_version[row['version']].update(row['calls'])
    for name, n in sorted(by_version['base'].items()):
        print(name, n, by_version['new'][name])
        assert by_version['new'][name] <= n


if __name__ == '__main__':
    turns('turns', ('initial', 'view', 'save', 'rng'), 'ns', 1e6)
    turns('web', ('view', 'save'), 'ms', 1)
    previews()
    counts()

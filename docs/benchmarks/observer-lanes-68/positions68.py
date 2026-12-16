"""Descriptive comparison only. Never selects or filters samples for the trial."""
from statistics import median
import json

from study68 import RAW, read, check
from timing import analyze, samples


def positions():
    result = analyze()
    check(result, 'results')
    eligible = {block['index']: block['accepted'] for block in result['screen']['blocks']
                if block['kind'] == 'restore' and block['turn'] == 736}
    pairs = {}
    for line in (RAW / 'sessions.jsonl').read_text().splitlines():
        row = json.loads(line)
        if row['kind'] != 'restore' or row['turn'] != 736:
            continue
        if row['cycle'] * 5 + row['attempt'] == eligible[row['block']]:
            pairs.setdefault(row['block'], {})[row['arm']] = samples(row)
    assert len(pairs) == 6 and all(set(pair) == {'K', 'Q'} for pair in pairs.values())
    print('| Restore within session | K (ms) | Q (ms) | Wins for Q |')
    print('| --- | ---: | ---: | ---: |')
    for i in range(4):
        control, candidate = [[pair[arm][i] for pair in pairs.values()] for arm in 'KQ']
        wins = sum(m < k for k,m in zip(control, candidate, strict=True))
        print(f'| {i+1} | {median(control):,.2f} | {median(candidate):,.2f} | {wins}/6 |')


if __name__ == '__main__':
    positions()

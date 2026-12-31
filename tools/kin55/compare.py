"""Compare full opening saves independently of the transient family menu."""
from collections import Counter
from pathlib import Path
import json
import sys

plan = json.loads(Path('docs/verification/kin55/plan.json').read_text())


def read(path):
    rows = {}
    for line in Path(path).read_text().splitlines():
        row = json.loads(line)
        key = row['start'], row['full']
        assert key not in rows, key
        rows[key] = row
    return rows


before, after = map(read, sys.argv[1:])
print('Unpaired:', sorted(set(before) ^ set(after)))
assert before.keys() == after.keys() and len(before) == plan['paired_openings']
for k, row in before.items():
    if (k[0], not k[1]) not in after:
        raise ValueError(k)
    for field in ('saved', 'draws', 'marriages'):
        assert row[field] == after[k][field], (k, field)
    assert set(map(int, after[k]['limits'])) <= {0, 1, 2, 3, 4, 6, 8, 120}
print(len(before), 'matched saves, draw counts and opening marriage counts')
for version, data in [('before', before), ('after', after)]:
    counts = sum((Counter(row['limits']) for row in data.values()), Counter())
    print(version, 'male candidates by allowance', sorted((int(k), v) for k, v in counts.items()))
for full in (False, True):
    for start, count in [('184-02', 1), ('217-07', 0), ('221-07', 2), ('234-02', 3), ('279-11', 2)]:
        assert after[start, full]['limits'].get('120', 0) == count

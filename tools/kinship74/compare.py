"""Pair the browser samples.  The last case exercises the return command."""
import json
from pathlib import Path

root = Path('build/kinship74')


def read(stage):
    rows = list(map(json.loads, (root / f'{stage}-ui.jsonl').read_text().splitlines()))
    assert len(rows) == 4
    return {row['name']: row for row in rows}


before, after = read('before'), read('after')
assert before.keys() == after.keys() == {
    f'{theme}-{locale}' for theme in ('court', 'oil') for locale in ('ja', 'zh-Hant')
}
for name, row in after.items():
    old = before[name]
    assert old['council'] == row['council']
    assert len(row['ratios']) == 4 and min(row['ratios']) >= 4.5
    assert row['reads'] == 1 and not row['errors']
    assert row['returned'] == (name == 'oil-zh-Hant')
    assert row['closed'] == row['narrow']
    for view in ('xs', 'phone'):
        wife, side, girl, son = row[view]
        assert wife == girl < side == son
        assert old[view][0] > old[view][1]
    print(name, 'closed title', old['ratios'][1], '->', row['ratios'][1])

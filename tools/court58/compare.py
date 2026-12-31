"""Pair both map sizes by scenario and retain unpaired and changed samples."""
from pathlib import Path
import json

out = Path('docs/verification/court58')


def indexed(path):
    lines = path.read_text().splitlines()
    rows = {(r['start'],r['full']):r for r in map(json.loads,lines)}
    assert len(rows)==len(lines)
    return rows


before = indexed(out.parent/'kin57/after.jsonl')
after = indexed(Path('build/court58/after.jsonl'))
changes = [[*k, sorted(n for n,v in after[k].items() if v != before[k].get(n))]
           for k in sorted(before.keys()&after.keys()) if before[k]!=after[k]]
diff = dict(pairs=len(before.keys()&after.keys()),changes=changes,
            unpaired=sorted(before.keys()^after.keys()))
(out/'comparison.json').write_text(json.dumps(diff,indent=2)+'\n')
assert diff==dict(pairs=60,changes=[['200-01',full,['limits','saved']] for full in (False,True)],unpaired=[]),diff
print(diff)
for full in (False,True):
    key = '200-01', full
    counts = dict(before[key]['limits'])
    counts['0'] -= 1
    assert after[key]['limits']==counts

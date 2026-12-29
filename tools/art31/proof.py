"""Verify recorded game digests, report the exposure and save unused pose measurements."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from remake import local_portrait_data as data

build = Path('build/art31')
docs = Path('docs/verification/art31')
poses = json.loads((build/'poses.json').read_text())
roster = json.loads((docs/'portraits.json').read_text())
base = json.loads((docs.parent/'turn25/officers.json').read_text())
ref = Counter(row[0] for row in base.values())
used = set()
zones = {}
for digest, (path, key, x, y, *_) in roster.items():
    assert poses[key] == [x, y, digest]
    assert sha256((Path('game/assets')/path).read_bytes()).hexdigest() == digest
    assert abs(x) <= 25 and -10 < y <= 16
    used.add(key)
    zones[Path(path).stem] = 4 + (x >= 10) - (x <= -10) - 3*(y >= 10)
print('encodes', len(poses), 'published', len(used))
print('yaw max', max(abs(poses[k][0]) for k in used))
print('pitch extrema', min(poses[k][1] for k in used), max(poses[k][1] for k in used))
print('tighter frames', sum(k.endswith('_tight') for k in used))
print('reference',len(base),[ref[z] for z in range(6)])
for gender, rows in enumerate(data.HOME_WEIGHTS):
    for scope in ('home','regional'):
        counts = Counter()
        if scope == 'home':
            for i, w in enumerate(rows, 8 if gender else 1):
                counts[zones[f'clerk-{i:02}']] += w
        else:
            for group, pair in data.WEIGHTS.items():
                for i, w in pair[gender]:
                    counts[zones[f'local-{group}-{i}']] += w
        pct = [100*counts[z]/sum(counts.values()) for z in range(6)]
        err = max(abs(pct[z] - 100*ref[z]/len(base)) for z in range(6))
        assert err < 1
        print(scope, ['male','female'][gender], [round(x,3) for x in pct], 'max pp', round(err,4))
with (docs/'unused.csv').open('w') as f:
    f.write('candidate,yaw,pitch,sha256\n')
    for key in sorted(poses.keys()-used):
        print(key,*poses[key],sep=',',file=f)

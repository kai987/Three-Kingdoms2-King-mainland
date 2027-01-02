"""Use the existing turn25 landmarks & SFace on installed WebPs, without resizing assets."""
import csv
import json
from pathlib import Path
import sys

from install import OUT, GAME, digest

sys.path.insert(0, 'tools/turn25')
import alignment
import scan

assets = GAME / 'assets'
changes = json.loads((GAME / 'config/portrait-revisions.json').read_text())
with (OUT / 'crops.csv').open() as f:
    crops = {row['key']: row for row in csv.DictReader(f)}
targets = {GAME / k for k, v in changes.items() if v['after']}
assert {p.stem for p in targets} == set(crops)
# Use active officer paintings and costumes, the current clerk busts, family and regional fallback art.
pool = {p for folder in ('officers','court/rulers','frontier','court/people/bust')
        for p in (assets / folder).rglob('*.webp')
        if not (p.parent == assets / 'frontier' and (p.stem.startswith('local-') or
                (p.parent/'bust'/p.name).exists()))}
inventory, poses, vectors, missing = {}, {}, {}, []
try:
    for path in sorted(pool):
        yaw, pitch, sha = scan.score(path)
        inventory[str(path)] = sha
        if yaw is None:
            missing.append(str(path))
            continue
        views = scan.known[sha]
        vectors[path] = alignment.feature(path, dict(sha=sha, pose=views))
        if path in targets:
            c = crops[path.stem]
            side, y, hair = int(c['side']), int(c['y']), int(c['hair'])
            assert 5*side <= 100*(hair-y) <= 10*side
            assert abs(yaw)<=25 and -10<pitch<=16 and (abs(yaw)>=10 or pitch<=0), path
            assert sha == changes[str(path.relative_to(GAME))]['after']
            raw = OUT / 'raw' / (c['sheet']+'.png')
            poses[path.stem] = dict(sha=sha, source=digest(raw.read_bytes()), side=side,
                gap=hair-y, yaw=yaw, pitch=pitch, views=views)
    pairs = []
    for first, second in [('he','nanyang'),('mu','huangfu'),('qiu','cai'),('qiu','yuan'),('cai','yuan')]:
        pa,pb = (assets/'officers'/('historical-lady-'+k+'.webp') for k in (first,second))
        pairs.append([first, second, round(float(vectors[pa] @ vectors[pb]), 6)])
    (OUT/'pairs.json').write_text(json.dumps(pairs,indent=2)+'\n')
finally:
    scan.model.detector.close()
assert len(poses) == len(targets)
for p in sorted(targets):
    scores = sorted(((round(float(v @ vectors[p]),6),str(q)) for q,v in vectors.items()
                     if q!=p),reverse=True)
    poses[p.stem].update(nearest=scores[:3], review=[s for s in scores if s[0]>=.80])
    print(p.stem,scores[0][0],Path(scores[0][1]).stem)
print(len(pool),'measured',len(vectors),'missing',len(missing))
(OUT/'angles.json').write_text(json.dumps(poses,indent=2)+'\n')
(OUT/'gallery.json').write_text(json.dumps(dict(inventory=inventory,missing=missing),indent=1)+'\n')

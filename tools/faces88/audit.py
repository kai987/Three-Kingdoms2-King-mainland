"""Measure full-pool nearest neighbors, all seven-way pairs and portrait framing."""
import csv
from itertools import combinations
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from install import OUT, GAME, digest, previous, write
sys.path.insert(0, 'tools/turn25')
import alignment
import scan
import numpy as np

REF = json.loads(Path('docs/verification/faces87/gallery.json').read_text())['inventory']
SEVEN = ['mu', 'teng', 'zhu', 'yan', 'zhang', 'xu', 'qinghe']


def measure(path):
    yaw, pitch, sha = scan.score(path)
    assert yaw is not None, path
    views = scan.known[sha]
    p = alignment.aligned(views)
    span = np.linalg.norm(p[11:13]-p[13:15])
    return dict(yaw=yaw, pitch=pitch, views=views, sha=sha, eyeSpan=round(float(span),6))


def check():
    changes = json.loads((OUT/'changes.json').read_text())
    with (OUT/'crops.csv').open() as f:
        crops = {row['key']: row for row in csv.DictReader(f)}
    targets = {GAME / rel for rel in changes}
    assert {p.stem for p in targets} == set(crops)
    assert len(REF)==3234 and set(str(p) for p in targets)<=set(REF)
    thumbs = {p.parent/'thumb'/p.name for p in targets if p.parent.name=='rulers'}
    vectors, poses, old_vectors = {}, {}, {}
    for name, original in REF.items():
        path = Path(name)
        sha = digest(path.read_bytes())
        if path not in targets | thumbs:
            assert sha == original
            cached = Path('build/faces88/vec')/(sha+'.npy')
            if '--cached' in sys.argv and cached.exists():
                vectors[path] = np.load(cached)
                continue
        info = measure(path)
        vectors[path] = alignment.feature(path, dict(sha=sha,pose=info['views']))
        if path in thumbs:
            assert sha != original
            continue
        if path not in targets:
            continue
        key = path.stem
        row = changes[str(path.relative_to(GAME))]
        assert row['before']==original and row['after']==sha
        yaw, pitch = info['yaw'], info['pitch']
        assert abs(yaw)<=25 and -10<pitch<=16 and (abs(yaw)>=10 or pitch<=0), path
        c = crops[key]
        side, y, hair = int(c['side']), int(c['y']), int(c['hair'])
        assert 5*side <= 100*(hair-y) <= 10*side
        raw = OUT / 'raw' / (c['sheet']+'.png')
        with TemporaryDirectory() as folder:
            old = Path(folder)/path.name
            old.write_bytes(previous(path))
            baseline = measure(old)
            assert baseline['sha']==original
            old_vectors[path] = alignment.feature(old,dict(sha=original,pose=baseline['views']))
        poses[key] = dict(**info, source=digest(raw.read_bytes()), side=side,
                          gap=hair-y, oldSpan=baseline['eyeSpan'])
    assert len(poses)==len(targets)
    bao = poses['san14-candidate-0825']
    assert bao['eyeSpan']>bao['oldSpan']
    pairs = []
    for a, b in combinations(SEVEN, 2):
        pa, pb = [GAME/'assets/officers'/('historical-lady-'+k+'.webp') for k in (a, b)]
        before, after = [round(float(v[pa] @ v[pb]),6) for v in (old_vectors,vectors)]
        pairs.append(dict(a=a,b=b,before=before,after=after))
    write(OUT/'comparison.json',pairs)
    for p in sorted(targets):
        scores = sorted(((round(float(v @ vectors[p]),6),str(q)) for q,v in vectors.items()
                         if q!=p and not (q in thumbs and q.name==p.name)),reverse=True)
        poses[p.stem].update(nearest=scores[:3], review=[s for s in scores if s[0]>=.80])
        print(p.stem,scores[0][0],Path(scores[0][1]).stem)
    print(len(vectors),'measured',len(poses),'changed',bao['oldSpan'],bao['eyeSpan'])
    write(OUT/'angles.json',poses)


if __name__=='__main__':
    try:
        check()
    finally:
        scan.model.detector.close()

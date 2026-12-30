"""Read-only rerun of art37 matching and an independent within-face texture check."""
import hashlib
import json
from pathlib import Path
import sys
import cv2
import numpy as np

sys.path.insert(0, 'tools/turn25')
import alignment
import scan as poses

poses.known.clear()  # Ignore legacy measurements on independent runs.
root = Path('docs/verification/art37')
out = Path('build/art38')
out.mkdir(exist_ok=True, parents=True)
base = json.loads((root / 'base.json').read_text())
installed = json.loads((root / 'installed.json').read_text())
prior = json.loads((root / 'compare.json').read_text())
assert list(map(int, base)) == list(range(1316))


def interior(path, a):
    """Sample numeric intensities in eye-relative coordinates. No image output."""
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    left, right = a[11:13], a[13:15]
    span = right - left
    cross = np.array([-span[1], span[0]])
    y, x = np.mgrid[-.29:.82:35j, -.57:.57:37j]
    # Centre the lower part on the mouth, not on the beard or cap.
    origin = (left + right) / 2
    mid = (a[17:19] + a[19:21]) / 2
    shift = np.dot(mid-origin, span) / np.dot(span, span)
    p = (origin + (x + shift * np.clip(y/.76, 0, 1))[..., None] * span +
         y[..., None] * cross) * len(image)
    val = cv2.remap(image, p.astype(np.float32), None, cv2.INTER_LINEAR).astype(np.float32)
    mask = (abs(x) < .57 - .3 * np.maximum(0, y-.13)) & (y < .8)
    val = cv2.GaussianBlur(val, (3,3), .75) - cv2.GaussianBlur(val, (0,0), 4.0)
    val[~mask] = 0
    return val / np.linalg.norm(val)


def evaluate():
    vec, texture, cards = [], [], []
    for i, r in base.items():
        file = Path('game') / r['path']
        sha = hashlib.sha256(file.read_bytes()).hexdigest()
        assert sha == installed.get('/'+r['path'], r)['sha']
        cached = Path('build/art37/poses') / (sha+'.json')
        if '--cache' in sys.argv and cached.exists():
            pose = json.loads(cached.read_text())
        else:
            assert poses.score(file)[0] is not None, i
            pose = poses.known[sha]
        a = alignment.aligned(pose)
        vec.append(alignment.feature(file, {'sha':sha, 'pose':pose}))
        texture.append(interior(file,a))
        scale = max(a[13]-a[11], (a[10]-a[6])*.73)
        # CSS viewport only. Eye midpoint sits about 35% down the comparison box.
        box = min(1., 2.10*scale)
        cards.append([round(float(v),6) for v in
                      (np.clip((a[3]+a[5])/2-box*.5,0,1-box),
                       np.clip(a[6]-box*.35,0,1-box),box,a[0])])
    return np.stack(vec),np.stack(texture),cards


try:
    vectors, textures, cards = evaluate()
finally:
    poses.model.detector.close()
ids = np.array([r['key'] for r in base.values()])
eligible = np.triu(ids[:,None] != ids[None,:],1)
assert np.triu(~(ids[:,None] != ids[None,:]),1).sum() == len(prior['same']) == 98
scores = vectors @ vectors.T
values = textures.reshape(len(base),-1)
within = np.maximum(values @ values.T, values @ textures[:,:,::-1].reshape(len(base),-1).T)
flagged = set(zip(*np.where(eligible & (scores >= .85))))
previous = {(i,j):s for i,j,_,s in prior['other']}
assert flagged == previous.keys(), (len(flagged),len(flagged ^ previous.keys()))
for (i,j),s in previous.items():
    assert abs(s - float(vectors[i] @ vectors[j])) < .000006
others = np.where(eligible & (scores < .85),within,-np.inf)
extra = [divmod(int(k),len(ids)) for k in np.argsort(-others.ravel(),kind='stable')[:120]]
ordered = sorted(previous,key=lambda t:(-previous[t],*t)) + extra
covered = {k for pair in ordered for k in pair}
nearest = np.where(eligible | eligible.T, scores, -np.inf).argmax(axis=1)
extra_pairs = {tuple(sorted((i, int(j)))) for i, j in enumerate(nearest) if i not in covered}
ordered += sorted(extra_pairs, key=lambda t: (-round(float(scores[t]), 5), *t))
assert {k for pair in ordered for k in pair} == set(range(len(ids)))
pairs = [[i,j,previous.get((i,j),round(float(scores[i,j]),5)),round(float(within[i,j]),5)]
         for i,j in ordered]
result = {'eligible':int(eligible.sum()), 'same':len(prior['same']), 'primary':len(previous),
          'supplement':len(extra), 'coverage':len(extra_pairs), 'cards':cards,'pairs':pairs}
dest = out/('scan-cache.json' if '--cache' in sys.argv else 'scan.json')
dest.write_text(json.dumps(result,separators=(',',':'))+'\n')
print(dest,result['eligible'],len(flagged),len(extra),len(set(tuple(sorted((ids[i],ids[j]))) for i,j in ordered)))

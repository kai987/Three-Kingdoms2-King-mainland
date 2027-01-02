"""Measure spot candidates on the cheek and nose bridge. Results require visual review."""
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory
from install import previous
import cv2
import numpy as np

sys.path.insert(0, 'tools/turn25')
import alignment
import scan


def inspect(path, views):
    p = alignment.aligned(views)
    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    # Cheek contours follow the tilt of the eye line. Avoid eyes, nostrils and mouth.
    side = len(img)
    left, right, nose = [p[j:j+2]*side for j in (11, 13, 7)]
    span = np.linalg.norm(right-left)
    ex = (right-left)/span
    ey = np.array([-ex[1], ex[0]])
    h = max(float((nose-left) @ ey), .21*span)
    yy, xx = np.mgrid[:side,:side] - np.array([left[1],left[0]])[:, None, None]
    x = (xx*ex[0]+yy*ex[1])/span
    y = (xx*ey[0]+yy*ey[1])/h
    mid = float((nose-left) @ ex / span)
    cheeks = (x>-.015)&(x<1.015)&(y>.46)&(y<1.06)&(abs(x-mid)>.18)
    bridge = (x>.12)&(x<.88)&(y>.41)&(y<.81)
    radius = max(2, round(.052*span))
    diff = cv2.medianBlur(img, 2*radius+1).astype(float)-img
    peaks = []
    for i, j in zip(*np.where((diff>=10)&(cheeks|bridge))):
        if not radius<=i<side-radius or not radius<=j<side-radius:
            continue
        window = img[i-radius:i+radius+1,j-radius:j+radius+1]
        if img[i,j] > window[radius-1:radius+2,radius-1:radius+2].min():
            continue
        ring = np.concatenate([window[0],window[-1],window[1:-1,0],window[1:-1,-1]])
        # A wrinkle, cast shadow edge or loose hair tends to have a dark continuation.
        contrast = min(diff[i,j], float(np.percentile(ring, 12)) - img[i,j] + 2)
        if contrast>=9 and np.median(ring)>65:
            peaks.append((round(contrast),int(j),int(i)))
    found = []
    for c, x, y in sorted(peaks, reverse=True):
        if all((x-a)**2+(y-b)**2 > (.048*span)**2 for _,a,b in found):
            found.append([c,x,y])
    return dict(score=sum(min(32,s) for s,_,_ in found[1:]), peaks=found)


def main():
    source = Path('docs/verification/faces87/gallery.json')
    out = Path('docs/verification/faces88')
    pool = json.loads(source.read_text())['inventory']
    assert sys.argv[1:] in (['before'], ['after'])
    before = sys.argv[1] == 'before'
    if not before:
        pool = json.loads((out/'changes.json').read_text())
        pool = {'game/'+k: v['after'] for k, v in pool.items()}
    rows = {}
    with TemporaryDirectory() as scratch:
        for name, sha in pool.items():
            path = Path(name)
            yaw, _, actual = scan.score(path)
            if before and sha != actual:
                baseline = Path(scratch)/path.name
                baseline.write_bytes(previous(path))
                path = baseline
                yaw, _, actual = scan.score(path)
            assert sha == actual, name
            rows[name] = inspect(path, scan.known[sha]) if yaw is not None else None
    body = ',\n'.join(json.dumps(k)+': '+json.dumps(v) for k,v in rows.items())
    (out/('skin-'+sys.argv[1]+'.json')).write_text('{\n'+body+'\n}\n')
    print(len(rows), 'undetected', sum(x is None for x in rows.values()))


if __name__ == '__main__':
    try:
        main()
    finally:
        scan.model.detector.close()

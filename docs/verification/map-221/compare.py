"""Independently sample shipped pixels at fixed cell centres with the offline survey."""
from pathlib import Path
import json
import sys

import cv2
import numpy as np
from geographic_grid import inverse

cv2.setNumThreads(1)
assets = Path('game/assets')
y, x = np.mgrid[1:1024:4, 1:1352:4].astype(float)


def pixels(path, wide, scale, alpha=False):
    raw = cv2.imread(str(path), cv2.IMREAD_UNCHANGED if alpha else cv2.IMREAD_COLOR)
    h, w = raw.shape[:2]
    if wide:
        lon, lat = inverse(x+.5/scale, y+.5/scale)
        u, v = (lon-72)*w/72-.5, (50-lat)*h/60-.5
        assert 0 <= u.min() <= u.max() < w-1 and 0 <= v.min() <= v.max() < h-1
        if alpha:
            raw = raw[:, :, 3]
        return cv2.remap(raw, u.astype('f'), v.astype('f'), cv2.INTER_LINEAR).astype('f')
    assert (w, h) == (1352*scale, 1024*scale)
    samples = raw[(y*scale).astype(int), (x*scale).astype(int)]
    return (samples[:, :, 3] if alpha else samples).astype('f')


reference = pixels(assets/'map-wide.webp', True, 4)
result = {'samples': x.size}
for label, path in [('baseline', Path(sys.argv[1])), ('campaign', assets/'map-regions.webp')]:
    error = abs(pixels(path, False, 4)-reference)
    result[label] = dict(mae=round(float(error.mean()), 4), p95=round(float(np.percentile(error, 95)), 3))
assert result['campaign']['mae'] < min(10, result['baseline']['mae'])
for layer in ('spring.webp', 'summer.webp', 'autumn.webp', 'winter.webp', 'land.png'):
    expected = pixels(assets/('map-wide-'+layer), True, 1, True)
    observed = pixels(assets/('map-'+layer), False, 1, True)
    error = abs(observed-expected)
    assert error.mean() < 1
    result[layer] = dict(alpha_mae=round(float(error.mean()), 4), max=int(error.max()))
print(json.dumps(result, indent=2))

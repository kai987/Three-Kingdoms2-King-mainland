"""Measure headroom in the final light-background WebPs. No image writes."""
import json
from pathlib import Path

import cv2
import numpy as np

rows = json.loads(Path('docs/verification/art31/portraits.json').read_text())
margins = []
for path, key, x, y, *rest in rows.values():
    if not path.startswith('frontier/bust/local-'):
        continue
    pixels = cv2.imread('game/assets/' + path, cv2.IMREAD_GRAYSCALE)
    assert pixels.shape == (274, 274)
    # At least four dark pixels across the central 70% of the pale field.
    crown = int(np.argmax((pixels[:, 42:-42] < 165).sum(axis=1) >= 4))
    assert 0 < crown <= 27, (path, crown)
    margins.append(crown)
assert len(margins) == 1220
print('regional pixels (min, 5%, median, 95%, max)', np.percentile(margins,[0,5,50,95,100]).tolist())
print('within 5-10%', sum(value >= 14 for value in margins), 'of', len(margins))

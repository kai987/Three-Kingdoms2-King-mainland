"""Compare local and packaged game captures without re-encoding them."""
from pathlib import Path
import sys

from PIL import Image, ImageChops, ImageStat

local, packed = map(Path, sys.argv[1:])
assert (local / 'views.json').read_bytes() == (packed / 'views.json').read_bytes()
print('Identical view boxes, title text, positions, font sizes and rendered widths')
for stem in ('before', 'after', 'before-mobile', 'after-mobile'):
    name = stem + '.jpg'
    with Image.open(local / name) as first, Image.open(packed / name) as second:
        assert first.size == second.size
        diff = ImageChops.difference(first, second)
        print(name, first.size, 'changed bounds', diff.getbbox(),
              'max RGB delta', [hi for _, hi in diff.getextrema()],
              'mean absolute delta', [round(v, 5) for v in ImageStat.Stat(diff).mean])

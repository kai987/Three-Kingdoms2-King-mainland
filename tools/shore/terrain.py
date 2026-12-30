"""Read the locked playable water grid. Coordinates are in EQC world units."""
import json
import zlib
from pathlib import Path
import numpy as np
import rasterio
from rasterio import features
from shapely.geometry import shape

OUT = Path('docs/verification/shore')


def read(name):
    return json.loads(Path(f'game/map-{name}.js').read_text().split('=', 1)[1].strip(';\n'))


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'))


def water(x, y, w, h):
    with rasterio.open('docs/verification/map-554/water.tif') as ds:
        return ds.read(1, window=rasterio.windows.Window(8*(x+312), 8*(y+300), 8*w, 8*h))


def land(x, y, w, h):
    wet = water(x, y, w, h)
    transform = rasterio.Affine(1/8, 0, x, 0, 1/8, y)
    polygons = [shape(g).buffer(0) for g, v in features.shapes(wet, mask=wet == 0, transform=transform)]
    return sorted(polygons, key=lambda p: -p.area)


def ll(p):
    return [round(p[0]/26+72, 8), round(50-p[1]/30, 8)]


# Paired DEM window [1400,1476) × [390,500), 2 samples per unit.
dem = np.frombuffer(zlib.decompress((OUT/'heights.zlib').read_bytes()),dtype='<i2').reshape(220,152)
source = Path('build/m507/height.bin')
if source.exists():
    full = np.memmap(source,dtype='<i2',mode='r',shape=(4200,4368))
    assert np.array_equal(full[1380:1600,3424:3576],dem)

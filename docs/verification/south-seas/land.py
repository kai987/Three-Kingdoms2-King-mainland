"""Verify all five new entrances against the underlying water after grid alignment."""
import sys
import rasterio
from rasterio.windows import Window
sys.path.insert(0, 'source')
from remake import mining

with rasterio.open('docs/verification/map-554/water.tif') as water:
    for key in sorted(mining.SOUTH_SEAS):
        x, y = mining.SITES[key][5]
        lat, lon = 50 - y / 30, 72 + x / 26
        row, col = water.index(lon, lat)
        assert 0 <= row < water.height and 0 <= col < water.width
        assert water.read(1, window=Window(col, row, 1, 1)).item() == 0
        print(key, x, y, row, col, 'dry')

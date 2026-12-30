"""Offline geographical sampling for the cylindrical overview, independent of campaign rules."""
import argparse
from base64 import b64decode, b64encode
import json
from pathlib import Path

import numpy as np

from build_geography import config, encode
from geographic_grid import GAME, forward, inverse, polygon, resample_elevations, vectors
from geographic_routes import stroke
from river_widths import river_art


BOUNDS = (72, -10, 144, 50)
W, H = 1872, 1800


def project(points):
    return (np.asarray(points) - [72, 50]) * [26, -30]


def runs(mask):
    # Split at row boundaries. Seasonal overlays duplicate each row separately.
    for y, row in enumerate(mask):
        edges = np.flatnonzero(np.diff(np.r_[False, row, False]))
        for a, b in edges.reshape(-1, 2):
            yield [int(y * mask.shape[1] + a), int(b - a)]


def landscape(cache, fetch):
    land = np.zeros((H // 2, W // 2), dtype=bool)
    for _, ring in vectors(cache, 'land', fetch, BOUNDS):
        polygon(land, project(ring), None)
    water = np.zeros_like(land)
    for name, ring in vectors(cache, 'lakes', fetch, BOUNDS):
        if not any(term in name for term in ('Reservoir', 'Dam', 'Saktagychy')):
            polygon(water, project(ring), True)
    major = {'Ile', 'Tarim', 'Indus', 'Ganges', 'Brahmaputra', 'Mekong', 'Amur', 'Kapuas'}
    for name, line in vectors(cache, 'rivers_lake_centerlines', fetch, BOUNDS):
        if name and len(line) >= 2:
            stroke(water, project(line), 3 if name in major else 1.4)

    # Respect the complete campaign shoreline and historical channels. A cell
    # centre maps back to its old grid ID, never to a stretched bounding box.
    atlas = json.loads((GAME / 'map-geography.js').read_text().split('=', 1)[1].strip(' ;\n'))
    raw = np.frombuffer(b64decode(atlas['land']), dtype=np.uint8)
    base = np.repeat(raw >> 6, (raw & 63) + 1).reshape(512, 676)
    y, x = np.mgrid[:H // 2, :W // 2]
    lon, lat = 72 + (2*x+1)/26, 50 - (2*y+1)/30
    u, v = np.moveaxis((forward(np.stack([lon, lat], axis=-1)) // 2).astype(int), -1, 0)
    core = (u >= 0) & (v >= 0) & (u < 676) & (v < 512)
    costs = base[v[core], u[core]]
    land[core], water[core] = costs > 0, costs == 3
    dry = []
    for name, (a, b) in atlas['cities'].items():
        x, y = (project(inverse(a, b)) // 2).astype(int)
        if not land[y, x] or water[y, x]:
            dry.append(name)
            land[y, x], water[y, x] = True, False
    water &= land
    y, x = np.ogrid[:H, :W]
    lon, lat = np.broadcast_arrays(72+(x+.5)/26, 50-(y+.5)/30)
    z = resample_elevations(cache, fetch, lon, lat, 'extent-tiles.sha256', (44, 21, 57, 33))
    z[~land.repeat(2, axis=0).repeat(2, axis=1)] = 0
    geo = config('geographic-216')
    rivers, lanes = river_art(cache, fetch)
    art = dict(extent=True, riverArt=rivers,
               ridges={k: [name, project(pts).round(3).tolist()]
                       for k, (name, pts) in geo['watersheds'].items()},
               dry_basin=['柴達木', project(geo['basin']).round(3).tolist()])
    grid = dict(width=W//2, height=H//2, step=2, runs=encode(land.astype(np.uint8), 6))
    return dict(grid=grid, additions=list(runs(water)), geography=art, bounds=BOUNDS,
                dry=dry, riverLanes=lanes, levels=b64encode(z.tobytes()).decode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    parser.add_argument('--fetch', action='store_true')
    args = parser.parse_args()
    data = landscape(args.cache, args.fetch)
    lanes = json.dumps(data['riverLanes'], separators=(',', ':'))
    tidal = json.dumps(data['geography']['riverArt']['tidal'], separators=(',', ':'))
    (GAME / 'map-river-curves.js').write_text('globalThis.GameRiverCurves=' + lanes + ';\n'
                                              'globalThis.GameTidalCells=' + tidal + ';\n')
    (args.cache / 'extent.json').write_text(json.dumps(data, separators=(',', ':')))
    print('Grid', W, H, 'coastal/river cell corrections', data['dry'])

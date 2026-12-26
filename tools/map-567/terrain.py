"""One record per dated district. Run after sourcing tools/map-502/env.sh."""
from pathlib import Path
from zipfile import ZipFile
import csv
import json
import sqlite3
import sys

from affine import Affine
import numpy as np
from rasterio.features import rasterize
from rasterio.io import MemoryFile
from rasterio.windows import Window
from scipy.ndimage import distance_transform_edt
from shapely import from_wkb

DOC = Path('docs/verification/map-567')
GRID = 1050, 1092
CELLS = np.prod(GRID)


def load(layer):
    return json.loads(Path(f'game/map-{layer}.js').read_text().split('=', 1)[1].rstrip(';\n'))


def raster(runs):
    return np.concatenate([np.arange(a, b) for a, b in runs])


def temperature_rain():
    # WorldClim 2.1 monthly 10 arc-minute normals. Nearest non-ocean cell for islets.
    key_mask = None
    for var in ('tavg', 'prec'):
        key = 'wc2.1_10m_' + var
        total = np.zeros((444, 528), dtype='float64')
        with ZipFile('build/m553/climate/'+key+'.zip') as archive:
            for m in range(1, 13):
                with MemoryFile(archive.read(f'{key}_{m:02}.tif')) as mem, mem.open() as f:
                    grid = f.read(1, window=Window(1428, 168, 528, 444), masked=True)
                    if key_mask is None:
                        key_mask = grid.mask
                        take = tuple(distance_transform_edt(key_mask, return_distances=False, return_indices=True))
                    assert np.array_equal(grid.mask, key_mask)
                    raw = grid.data[take].astype('float64')
                    total += np.clip((raw - 5)/15, 0, 1) if var == 'tavg' else raw
        y = ((np.arange(GRID[0])*2+1)/5+12).astype(int)
        x = ((np.arange(GRID[1])*2+1)*6/26+12).astype(int)
        if var == 'tavg':
            yield key_mask[np.ix_(y, x)].ravel()
        yield total[np.ix_(y, x)].ravel()


def water_access():
    # Natural rivers only. Sea, roads and artificial canals do not qualify.
    db = sqlite3.connect('file:docs/verification/map-554/world.gpkg?mode=ro', uri=True)
    lines = []
    for geom, in db.execute("SELECT geom FROM hydro_reference WHERE dry=0"):
        assert geom[:2] == b'GP'
        offset = 8 + (0, 32, 48, 48, 64)[(geom[3] >> 1) & 7]
        lines.append((from_wkb(geom[offset:]), 1))
    db.close()
    mask = rasterize(lines, out_shape=GRID, transform=Affine(2/26, 0, 60, 0, -2/30, 60),
                     all_touched=True)
    return np.exp(-distance_transform_edt(1-mask).ravel()/3)


def main():
    out = Path(sys.argv[1]) if len(sys.argv)>1 else DOC
    code = out/'agro_data.py' if out != DOC else Path('source/remake/agro_data.py')
    atlas = load('survey')
    shapes = [s[2] for s in atlas['shapes']]
    extra = dict(zhouhu=load('zhouhu')['runs'])
    for layer in ('india', 'silk-road'):
        extra.update({k: s[2] for k, s in load(layer)['shapes'].items()})
    additions = {k: len(shapes)+i for i, k in enumerate(extra)}
    shapes.extend(extra.values())
    land = np.ones(CELLS, dtype=bool)
    land[raster(atlas['wet'])] = False
    dem = np.memmap('build/m507/height.bin', '<i2', 'r', shape=(4200, 4368)).reshape(1050,4,1092,4)
    elevation = np.maximum(0, dem.mean(axis=(1, 3))).ravel()
    relief = np.maximum(0, dem.max(axis=(1, 3)).ravel()).astype(float) - np.maximum(0, dem.min(axis=(1, 3)).ravel())
    coastal, heat, rain = temperature_rain()
    river = water_access()
    # Bounded gameplay proxy, not an archaeological measurement or crop model.
    level = 1 / (1 + relief/220)
    warmth = np.clip(heat/6.5, 0, 1)
    moisture = np.clip((rain-100)/700 + .42*river - np.maximum(rain-2100, 0)/6500, 0, 1)
    height = np.clip(1 - np.maximum(elevation-700, 0)/3800, 0, 1)
    score = (0.36*level + 0.26*moisture + 0.23*warmth + 0.15*river) * (.55+.45*height)
    weights = np.cos(np.radians(60 - (np.arange(CELLS)//1092*2+1)/30))
    stats = {}
    for i, runs in enumerate(shapes):
        pixels = raster(runs)
        dry = pixels[land[pixels]]
        if not len(dry):
            raise ValueError(f'No dry cells in shape {i}')
        w = weights[dry]
        def mean(values):
            return float(np.average(values[dry], weights=w))
        stats[i] = [len(dry), int(coastal[dry].sum()), round(mean(elevation)), round(mean(relief)),
                    round(mean(heat), 2), round(mean(rain)), round(100*mean(river)), round(1000*mean(score))]
    dates = {int(when): {**cities, **additions} for when, cities in atlas['dates'].items()}
    # A single production-weighted reference over all 30 controls, never a faction adjustment.
    numerator = denominator = 0
    with (DOC/'control.tsv').open() as f:
        for when, key, _, _, _, _, *months in list(csv.reader(f, delimiter='\t'))[1:]:
            idx = dates[int(when.replace('-', '')[:5])][key]
            weight = sum(map(int, months))
            numerator += weight * stats[idx][-1]
            denominator += weight
    center = round(numerator/denominator)
    # 0.30 per score unit (maximum +/-15%, rounded to 0.1 percentage point).
    coefficients = {i: int(np.clip(1000+round(.30*(s[-1]-center)), 850, 1150)) for i,s in stats.items()}
    table, editions = {}, {}
    with (out/'districts.tsv').open('w') as f:
        print('opening','city','shape','dry_cells','coastal_substitutions','elevation_m','relief_m',
              'warm_months','rain_mm','river_index','score','permille', sep='\t', file=f)
        for when, mapping in sorted(dates.items()):
            changed = {}
            for city, i in sorted(mapping.items()):
                value = coefficients[i]
                print(when, city, i, *stats[i], value, sep='\t', file=f)
                if table.setdefault(city, value) != value:
                    changed[city] = value
            if changed:
                editions[when] = changed
    with code.open('w') as f:
        print('"""Generated by tools/map-567/terrain.py. Production in per mille by opening survey."""', file=f)
        print('REFERENCE =',center,file=f)
        print('BASE = {',file=f)
        for city, value in sorted(table.items()):
            print(f'    {city!r}: {value},', file=f)
        print('}\nEDITIONS = {',file=f)
        for date, diff in editions.items():
            print(f'    {date}: {diff!r},', file=f)
        print('}',file=f)
    print('districts', sum(map(len, dates.values())), 'sites', len(table), 'reference', center,
          'range', min(coefficients.values()), max(coefficients.values()))


if __name__ == '__main__':
    main()

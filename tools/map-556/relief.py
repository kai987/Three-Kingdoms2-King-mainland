"""Constrain the archived, dated county mosaic to local watersheds and the playable coast."""
from collections import defaultdict
from pathlib import Path
import os
import sqlite3

import cv2
import fiona
import numpy as np
import rasterio
import rasterio.features as features
from affine import Affine
from skimage.segmentation import watershed
from skimage.morphology import skeletonize

cv2.setNumThreads(1)
source = Path('docs/verification/map-554')
output = Path(os.environ.get('MAP_556_OUT', 'docs/verification/map-556'))
output.mkdir(parents=True, exist_ok=True)
client = output/'map-survey.js' if 'MAP_556_OUT' in os.environ else Path('game/map-survey.js')
work = Path('build/m556')
work.mkdir(parents=True, exist_ok=True)
db = sqlite3.connect(f'file:{source}/world.gpkg?mode=ro', uri=True)
names = [''] + [r[0] for r in db.execute('select distinct site from district_index order by site')]
dates = defaultdict(dict)
for epoch, code, site, revision, x, y in db.execute(
        'select epoch,code,site,revision,x,y from district_index order by epoch,code'):
    dates[epoch][site] = (revision, x, y)
with fiona.open(source/'world.gpkg', layer='district_shapes') as layer:
    archive = {f.properties['revision']: f.geometry for f in layer}
origin = np.array([312, 300])
shape = (4200, 4368)
scale = Affine(1/13, 0, 60, 0, -1/15, 60)


def original(date):
    return features.rasterize(((archive[row[0]], names.index(site)) for site, row in dates[date].items()),
                              out_shape=(1050, 1092), transform=scale, dtype='uint8')


def disk(n):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*n+1, 2*n+1))


def prepare():
    # Read blocks in sequence. Each working cell records its 16 wet sub-samples.
    wet = np.zeros(shape, 'u1')
    with rasterio.open(source/'water.tif') as src:
        for y in range(0, shape[0], 100):
            a = src.read(1, window=((4*y, 4*y+400), (0, shape[1]*4)))
            wet[y:y+100] = a.reshape(100, 4, -1, 4).sum(axis=(1, 3))
    water = (wet >= 8).astype('u1')
    # Only open water connected to the seeded seas is sea. Recover the original bank
    # at capes and islands after a 5-unit neck filter, never jump across a spit.
    sea = cv2.erode(water, disk(10))
    for x, y in [(1620, 750), (355, 1100), (1780, 260), (1180, 790), (1050, 1180)]:
        seed = tuple(map(int, (origin+[x, y])*2))
        if sea[seed[1], seed[0]] == 1:
            cv2.floodFill(sea, None, seed, 2)
    sea = (sea == 2).astype('u1')
    for _ in range(11):
        sea = cv2.dilate(sea, disk(1)) & water
    assert sea.sum() > 4_000_000
    dem = np.load('docs/verification/map-514/terrain.npz')['dem'].clip(0).astype('f4')
    local = cv2.GaussianBlur(dem, (0, 0), 1)
    high = local - cv2.GaussianBlur(dem, (0, 0), 3.5)
    prominence = np.arctan(high / 34) * 54 + np.arctan(local / 260) * 14
    ridge = cv2.resize(prominence, shape[::-1], interpolation=cv2.INTER_CUBIC)
    ridge += cv2.GaussianBlur((water-sea)*118, (0, 0), 2.3)
    cost = np.clip(ridge + 88, 0, 255).astype('u1')
    base = cv2.resize(original(18402), shape[::-1], interpolation=0)
    # Preserve inland extent. Only pull neighbouring *dry* shore back to its
    # connected land, without propagating districts across channels.
    shore = cv2.dilate(sea, disk(8)) != 0
    coast = ((base > 0) & (sea == 0)).astype('u1')
    # Preserve even sub-cell islands with a dry footprint on the 1/8 raster.
    _, islands = cv2.connectedComponents((base > 0).astype('u1'), connectivity=4)
    lost = np.where(np.bincount(islands.ravel(), coast.ravel()) == 0)[0]
    for k in lost[lost != 0]:
        remnant = (islands == k) & (wet < 16)
        assert remnant.any()
        coast[remnant] = 1
    del islands
    for _ in range(6):
        coast |= cv2.dilate(coast, disk(1)) & (shore & (water == 0)).astype('u1')
    # Fill enclosed dry omissions only. Leave unassigned hinterland, bays,
    # lakes and straits open. Do not recruit land from a different island.
    _, void, stats, _ = cv2.connectedComponentsWithStats(1-coast, connectivity=4)
    small = np.flatnonzero(stats[:, 4] <= 96)
    holes = np.isin(void, small) & (wet < 8)
    for _ in range(6):
        coast |= cv2.dilate(coast, disk(1)) & holes.astype('u1')
    print('enclosed dry holes', np.count_nonzero(holes & (coast > 0)), 'remaining', np.count_nonzero(holes & (coast == 0)))
    return wet, cost, coast, base > 0


def fitted(date, wet, cost, coast, coverage):
    base = cv2.resize(original(date), shape[::-1], interpolation=0)
    assert np.array_equal(base > 0, coverage)
    base[coast == 0] = 0
    for _ in range(12):
        missing = (base == 0) & (coast > 0)
        if not missing.any():
            break
        base[missing] = cv2.dilate(base, disk(1))[missing]
    assert np.array_equal(base > 0, coast)
    # Only move internal seams. Compact cores, historic seats and detached
    # islands remain seeds. Restrict competition to 6 game units either side.
    edges = np.zeros_like(base)
    for a, b, u, v in [(base[1:], base[:-1], edges[1:], edges[:-1]),
                       (base[:, 1:], base[:, :-1], edges[:, 1:], edges[:, :-1])]:
        seam = (a != b) & (a > 0) & (b > 0)
        u[seam] = v[seam] = 1
    dist = cv2.distanceTransform(1-edges, cv2.DIST_L2, 5)
    band = (dist < 12) & (base > 0)
    markers = base.copy()
    markers[band] = 0
    for site, (_, x, y) in dates[date].items():
        i, j = np.floor(([x,y]+origin)/2).astype(int)*4
        area = np.s_[j-5:j+9, i-5:i+9]
        patch = base[area]
        markers[area][patch == names.index(site)] = names.index(site)
        markers[j:j+4, i:i+4] = names.index(site)
    mask = cv2.dilate(band.astype('u1'), disk(1)) & coast
    # Bias towards the documented seam in flat, featureless terrain.
    elevation = cost.astype('f4')
    elevation[band] -= .24 * dist[band]**2
    def compete():
        z = watershed(elevation, markers, mask=mask, connectivity=1)
        result = np.where(band & (z > 0), z, base)
        pieces = list(features.shapes(result, mask=result != 0))
        counts = np.bincount([int(v) for _,v in pieces])
        return result, pieces, counts
    result, pieces, counts = compete()
    # A watershed may pinch a narrow county in two. Preserve its original
    # central land connection as a seed, then solve the shared band again.
    protected = set()
    for geom, label in pieces:
        label = int(label)
        if counts[label] < 2 or label in protected:
            continue
        pts = np.array(geom['coordinates'][0], int)
        if np.prod(np.ptp(pts, axis=0)) <= 64:
            continue
        _, x, y = dates[date][names[label]]
        if cv2.pointPolygonTest(pts.astype('i4'), tuple(([x,y]+origin)*2), False) >= 0:
            continue
        protected.add(label)
    if protected:
        for label in sorted(protected):
            x,y,w,h = cv2.boundingRect((base==label).astype('u1'))
            region = np.s_[y:y+h,x:x+w]
            owned = base[region]==label
            skeleton = skeletonize(owned).astype('u1')
            markers[region][owned & (cv2.dilate(skeleton,disk(2))>0)] = label
        result,pieces,counts = compete()
    base = result
    # Rejoin severed mainland fragments. Keep pre-existing detached territories
    # and pieces separated by a real channel with no land neighbour.
    for geom, label in pieces:
        label = int(label)
        if counts[label] < 2:
            continue
        points = np.array(geom['coordinates'][0], int)
        x0,y0 = np.maximum(0, points.min(axis=0)-1)
        x1,y1 = points.max(axis=0)+1
        region = np.s_[y0:y1, x0:x1]
        patch = base[region]
        part = features.rasterize([geom], out_shape=patch.shape, transform=Affine.translation(x0,y0)).astype('u1')
        _,x,y = dates[date][names[label]]
        i,j = np.floor(([x,y]+origin)*2).astype(int)
        if x0 <= i < x1 and y0 <= j < y1 and part[j-y0,i-x0]:
            continue
        rim = (cv2.dilate(part, disk(1)) > part) & (patch != 0)
        if not rim.any() or part.sum() > 64:
            continue
        patch[part!=0] = np.bincount(patch[rim]).argmax()
    return base

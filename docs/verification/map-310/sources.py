"""Compare cell types including unclaimed terrain, independently of district ownership."""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
import zlib

import cv2
import numpy as np


def chart(name):
    return json.loads((Path('game')/name).read_text().partition('=')[2].strip(' ;\n'))


def decode(runs):
    raw = np.frombuffer(b64decode(runs), 'u1')
    return np.repeat(raw >> 6, (raw & 63) + 1)


def mask(size, rows):
    raw = np.zeros(size, bool)
    for p, n in rows:
        raw[p:p+n] = True
    return raw


regional = chart('map-geography.js')
physical = decode(regional['land'])
claims = decode(regional['districts'])
assert len(physical) == len(claims) == 676 * 512
assert np.array_equal(physical == 3, mask(len(physical), regional['water']))
assert not np.any((physical == 3) & mask(len(physical), regional['divides']))
assert np.all((claims == 0) | (physical == claims))

cache = Path('build/m310')
grid = (cache/'extent.json').read_bytes()
assert sha256(grid).hexdigest() == json.loads(Path('game/map-source/extent.json').read_text())['grid']
extent = json.loads(grid)
atlas = chart('world-chart.js')
source = Path('game/map-source/road-relief.zlib').read_bytes()
assert sha256(source).hexdigest() == atlas['reliefSha256']
road = np.frombuffer(zlib.decompress(source), 'u1')
land = decode(extent['grid']['runs'])
assert len(land) == len(road) == 936 * 900
assert np.array_equal(land, road > 0)
assert np.array_equal(mask(len(road), extent['additions']), road >= 128)
assert not (road[np.array(atlas['dry'][::2])] >= 128).any()
assert sum(b-a for a, b in zip(atlas['dry'][::2], atlas['dry'][1::2])) == len(extent['dry'])
wet_sites = []
for name, (x, y) in atlas['sites'].items():
    p = int((50-y)*15)*936 + int((x-72)*13)
    assert road[p] > 0
    if road[p] >= 128:
        wet_sites.append(name)

screens = {}
for site in ['okjeo','huangzhong']:
    old, new = [cv2.imread(str(cache/f'{site}-{side}.png')) for side in ['before','after']]
    assert old.shape == new.shape
    diffs = cv2.absdiff(old,new).max(axis=2)
    screens[site] = dict(pixels=diffs.size, changed=int((diffs>0).sum()), maxChannelDelta=int(diffs.max()))
print(json.dumps(dict(regional=dict(cells=physical.size,wet=int((physical==3).sum()),sea=int((physical==0).sum())),
    full=dict(cells=road.size,wet=int((road>=128).sum()),sea=int((road==0).sum())),
    reservedCityCells=extent['dry'],matchingWetSiteCells=wet_sites,screenComparisons=screens),indent=2))

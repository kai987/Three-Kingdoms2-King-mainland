"""Independently measure the delivered seasonal fields at every display pixel."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
GAME = ROOT/'game'
sys.path.insert(0, str(GAME))
from build_portrait_manifest import png_pixels

SIZE = (1352, 1024)
W, H = SIZE
assets = GAME/'assets'
relief = json.loads((GAME/'map-relief.js').read_text().split('=', 1)[1].strip(' ;\n'))
codes = bytes(v >> 6 for v in base64.b64decode(relief['runs']) for _ in range((v & 63)+1))
assert len(codes) == 676*512
_, water = png_pixels((GAME/'map-source/hydrology-ground.png').read_bytes(), SIZE)
mask = assets/'map-land.png'
_, rgba = png_pixels(mask.read_bytes(), SIZE)
land = bytearray(W*H)
addition = json.loads((GAME/'map-source/atlas-water.json').read_bytes())
extra = {p for start,length in addition['spans'] for p in range(start,start+length)}
for n, cost in enumerate(codes):
    y, x = divmod(n, W//2)
    i = y*2*W+x*2
    if cost and n not in extra and water[4*i:4*i+3] not in (b'\0\x2a\xf8', b'\x21\x45\xff'):
        land[i] = land[i+1] = land[i+W] = land[i+W+1] = 1
assert sum(land) == (251675-len(extra))*4
assert all(pixel == 255*expected for pixel, expected in zip(rgba[3::4], land))
sites = dict(western_mountains=(58,360), central_plain=(815,330), northern_steppe=(534,42),
             southern_hills=(310,760), sichuan=(381,510), luzon=(1143,962))
summary = dict(mask_sha256=hashlib.sha256(mask.read_bytes()).hexdigest(),
               mask_bytes=mask.stat().st_size, water_pixels=land.count(0), land_pixels=sum(land))
measurements = {}
for season in ('spring', 'summer', 'autumn', 'winter'):
    file = assets/('map-'+season+'.webp')
    body = file.read_bytes()
    assert len(body) < 2*1024*1024
    raw = subprocess.check_output(['dwebp', str(file), '-quiet', '-pam', '-o', '-'])
    head, pixels = raw.split(b'ENDHDR\n', 1)
    assert b'WIDTH 1352' in head and b'HEIGHT 1024' in head and len(pixels) == W*H*4
    water_errors = sum(1 for value, on_land in zip(pixels[3::4],land) if not on_land and value)
    assert water_errors == 0, (season, water_errors)
    means = {}
    for site, (x, y) in sites.items():
        points = [i*W+j for i in range(y-8,y+9) for j in range(x-8,x+9) if land[i*W+j]]
        means[site] = [sum(pixels[4*k+c] for k in points)//len(points) for c in range(4)]
    measurements[season] = dict(bytes=len(body), sha256=hashlib.sha256(body).hexdigest(),
                                water_errors=water_errors, rgba=means)
summary['total_bytes'] = sum(m['bytes'] for m in measurements.values())+summary['mask_bytes']
assert summary['total_bytes'] < 6*1024*1024
winter = measurements['winter']['rgba']
assert winter['western_mountains'][3] > winter['southern_hills'][3] > winter['luzon'][3]
for site in ('central_plain','sichuan'):
    green = measurements['summer']['rgba'][site]
    gold = measurements['autumn']['rgba'][site]
    assert green[1] > green[0] and gold[0] > gold[1]
    assert len({tuple(m['rgba'][site]) for m in measurements.values()}) == 4
print(json.dumps(dict(**summary, layers=measurements),indent=2))

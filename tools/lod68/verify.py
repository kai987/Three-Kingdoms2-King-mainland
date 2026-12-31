"""Recalculate map level acceptance from the committed tiles and measurements."""
import csv
import hashlib
import json
from pathlib import Path
from statistics import median
import subprocess
import sys

folder = Path('docs/verification/lod68')
plan = json.loads((folder / 'plan.json').read_text())
assets = Path('game/assets/map-426')
manifest = list(csv.DictReader((folder / 'tiles.tsv').open(), delimiter='\t'))
expected = {f'{season}eqc-{x}-{y}.webp' for season in ('', 'spring/', 'summer/', 'winter/')
            for x in range(-2, 12) for y in range(-2, 12)}
assert len(manifest) == plan['tiles']['count'] and {r['path'] for r in manifest} == expected
for row in manifest:
    for label, level, size in [('8', 'mid', 'medium'), ('16', '', 'source')]:
        path = assets / level / row['path']
        data = path.read_bytes()
        assert len(data) == int(row['bytes' + label])
        assert hashlib.sha256(data).hexdigest() == row['sha' + label], path
        if len(sys.argv) > 1:
            assert (Path(sys.argv[1]) / path.relative_to('game')).read_bytes() == data, path
        assert data[:4] == b'RIFF' and data[8:12] == b'WEBP'
        offset = 26 if data[12:16] == b'VP8 ' else 24
        if offset == 26:
            dims = [int.from_bytes(data[i:i+2], 'little') & 16383 for i in (26, 28)]
        else:
            assert data[12:16] == b'VP8X'
            dims = [int.from_bytes(data[i:i+3], 'little') + 1 for i in (24, 27)]
        assert dims == plan['tiles'][size], (path, dims)
small, large = (sum(int(r['bytes' + s]) for r in manifest) for s in ('8', '16'))
assert small / large < plan['tiles']['maxAggregateBytesRatio']
assert 1250*1202/(2498*2402) < plan['tiles']['maxDecodedPixelsRatio']
assert min(float(r['psnr']) for r in manifest) >= plan['tiles']['minRGBPSNR']
print('All tiles verified', small, large, round((1-small/large)*100, 2))
if '--assets-only' in sys.argv:
    sys.exit()
subprocess.run(['node', 'tools/gl61/map.cjs', str(folder/'map.json'), 'verify'], check=True)
read = lambda name: json.loads((folder / (name + '.json')).read_text())
assert len(read('panel')['rows']) == 30
for row in read('panel')['rows']:
    if row['fullscreen'] and row['zoom'] in (12, 16, 24):
        assert row['files'] and all(('/mid/' in name) == (row['zoom'] < 20) for name in row['files'])
        assert row['renderedPxPerUnit'] > row['zoom']*.55
assert not read('scenes')['errors'] and len(read('scenes')['results']) == 4
for name in ('restore-base','restore'):
    for row in read(name):
        assert not row['errors'] and not row['repeat']['writes']
        assert not row['restore']['jobs'] and row['restore']['box'] and row['pan']['writes'] == 1
fixed, current = read('limits-fixed'), read('limits')
assert not fixed['errors'] and not current['errors'] and len(current['rows']) == 27
saved = set()
for prev, now in zip(fixed['rows'], current['rows'], strict=True):
    for key in ('width','height','dpr','x','y','z','view','label','camera','limited'):
        assert prev[key] == now[key], (key, prev[key], now[key])
    def total(row):
        return sum((assets / name.removeprefix('/assets/map-426/')).stat().st_size for name in row['paths'])
    if now['z'] in (20,24) and now['width'] in (390,1440):
        assert now['paths'] and [p.replace('/mid/', '/') for p in now['paths']] == prev['paths']
        assert all('/mid/' in p for p in now['paths']) and 0 < now['pixels'] <= 8
        assert total(now) < total(prev) * .5 and 1250*1202 < 2498*2402 * .3
        saved.add((now['width'], now['z']))
        print('adaptive', now['width'], now['label'], total(prev), total(now))
    else:
        assert prev['paths'] == now['paths']
    if now['z'] >= 32:
        assert now['paths'] and all('/mid/' not in p for p in now['paths'])
assert saved == {(w,z) for w in (390,1440) for z in (20,24)}
g = read('gestures')
assert not g['errors'] and len(g['rows']) == 12
for mobile in (False, True):
    rows = [r for r in g['rows'] if r['mobile'] == mobile]
    assert all(r['settled'] and r['end'] == rows[0]['end'] and r['view'] == rows[0]['view'] for r in rows)
    for key in ('ms','writes'):
        values = [median(r[key] for r in rows if r['arm'] == arm) for arm in (0,1)]
        print('touch' if mobile else 'desktop', key, values)
        if key == 'writes':
            assert values[1] < values[0]

"""Check the actual overview input, source digests and unchanged campaign independently."""
import base64
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

BASE = 'b1c9beae50ef16c4c4a93d133b8bbfc86dc47eca'
cache = Path(sys.argv[1])
game = Path('game')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def previous(p):
    return subprocess.check_output(['git', 'show', f'{BASE}:{p}'])


receipt = json.loads((game/'map-source/extent.json').read_bytes())
for field in ('inputs', 'outputs'):
    for f, digest in receipt[field].items():
        assert sha((game/f).read_bytes()) == digest, f
raw = (cache/'extent.json').read_bytes()
assert sha(raw) == receipt['grid']
d = json.loads(raw)
assert d['bounds'] == [72, -10, 144, 50] and d['dry'] == receipt['dry']
assert receipt['stats']['pixels'] == [5616, 5400]
tiles = {}
for row in (game/'map-source/extent-tiles.sha256').read_text().splitlines():
    digest, name = row.split()
    assert sha((cache/'tiles'/name).read_bytes()) == digest
    tiles[name] = digest
assert set(tiles) == {f'{x}-{y}.png' for x in range(44,58) for y in range(21,34)}
for row in (game/'map-source/geographic-tiles.sha256').read_text().splitlines():
    digest, name = row.split()
    assert tiles[name] == digest
grid = d['grid']
assert (grid['width'],grid['height'],grid['step']) == (936,900,2)
cells = bytearray()
for code in base64.b64decode(grid['runs']):
    cells.extend(bytes([code >> 6])*((code & 63)+1))
assert len(cells) == 936*900
for p,n in d['additions']:
    assert p//936 == (p+n-1)//936 and all(cells[p:p+n])
    cells[p:p+n] = bytes([3])*n
assert cells.count(0) == receipt['stats']['sea']
assert cells.count(3) == receipt['stats']['water']
levels = base64.b64decode(d['levels'])
assert len(levels) == 1872*1800*2
samples = {}
for key, east, north, land in [
        ('shule',75.99,39.47,True), ('yueban-approx',76.8,45.5,True),
        ('java-west',106.8,-6.8,True), ('java',110.4,-7.45,True), ('java-east',113.4,-8.1,True),
        ('java-sea',110.4,-5,False), ('indian-ocean',110.4,-9.6,False),
        ('south-china-sea',115,15,False), ('tibet',86,32,True)]:
    x,y = round(26*(east-72)),round(30*(50-north))
    cell = cells[y//2*936+x//2]
    assert cell == int(land), (key,cell)
    p = (y*1872+x)*2
    samples[key] = dict(east=east,north=north,code=cell,m=int.from_bytes(levels[p:p+2],'little'))
assert samples['tibet']['m'] > 3500
unchanged = ['assets/map-regions.webp','assets/map-geographic-preview.webp','map-geography.js',
             'config/route-geometry.json','map-geo-bridges.js','assets/map-land.png',
             *[f'assets/map-{s}.webp' for s in ['spring','summer','autumn','winter']]]
for f in unchanged:
    assert previous(game/f) == (game/f).read_bytes()
assert not subprocess.check_output(['git','diff','--name-only',BASE,'--','game/data/campaigns','source/remake'])
passages = game/'config/route-passages.json'
a,b = json.loads(passages.read_bytes()),json.loads(previous(passages))
assert a['crossings'] == b['crossings'] and a['control'] == b['control']
assert [k for k,v in a['sources'].items() if b['sources'][k]!=v] == ['game/map-realms.js']
wide = json.loads((cache/'extent-report.json').read_bytes())
old = json.loads(Path('docs/verification/map-216/chart.json').read_bytes())
assert wide['cases'] == old['cases']
print(json.dumps(dict(baseline=BASE,tiles=len(tiles),samples=samples,grid=sha(raw),unchanged=unchanged,
                      equivalent_scenarios=len(wide['cases']),passages=len(a['control']),crossings=len(a['crossings']),
                      true_scale_degrees=math.degrees(math.acos(26/30)),
                      horizontal_scale={lat: (26/30)/math.cos(math.radians(lat)) for lat in [0,30,40,50]}),
                 indent=2))

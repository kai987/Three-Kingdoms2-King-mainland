"""Independent terrain, coastline and pre-2.9 route inventory checks."""
import base64
import hashlib
import json
from pathlib import Path
from struct import unpack
import subprocess
import zlib

repo = Path(__file__).resolve().parents[3]
game = repo / 'game'
data = game / 'map-source'
dem = unpack(f'<{1352*1024}H',zlib.decompress((data/'regional-metres.zlib').read_bytes()))
raw = json.loads((game/'map-relief.js').read_text().split('=',1)[1].strip(' ;\n'))
land = bytes(v>>6 for v in base64.b64decode(raw['runs']) for _ in range((v&63)+1))
plain = dict(cagayan=(1155,944), central_luzon=(1127,992), red_delta=(387,855))
spines = dict(cordillera=(1141,943), sierra_madre=(1170,945), zambales=(1110,995),
              north_vietnam=(315,841), hainan=(554,937))
heights = {}
for name,(x,y) in {**plain,**spines}.items():
    assert land[(y//2)*676+x//2],name
    h = dem[y*1352+x]
    assert (h<150 if name in plain else h>400), (name,h)
    heights[name] = [x,y,h]
for x in range(540,625,2):
    assert not land[446*676+x//2]
crossing = [(y,bool(land[y//2*676+290])) for y in range(864,917,2)]
assert crossing[0][1] and crossing[-1][1] and not dict(crossing)[892]

# Leizhou must project south of both flanking bays. Sample the connected
# isthmus at x=582 (110 E), not the small offshore islands.
tip = max(y for y in range(828,896,2) if land[y//2*676+291])
assert tip == 888
for y in range(846,tip+1,2):
    assert land[(y//2)*676+291]
    assert all(not land[(y//2)*676+x//2] for x in [560,620])
# Sample the mainland coast only. Ignore offshore islands.
def coast(left,right):
    edge=[]
    for x in range(left,right+1,2):
        y = next(y for y in range(800,870,2) if not land[(y//2)*676+x//2])
        edge.append([x,y])
    # Ignore the broad northeast trend. An indentation must have
    # points on both sides further south, within the same local window.
    notch = max(min(y1,y2)-y for x,y in edge for x1,y1 in edge if 0<x-x1<=24
                for x2,y2 in edge if 0<x2-x<=24)
    assert notch<=8
    return dict(edge=edge, max_notch=notch)

shore = dict(beihai=coast(490,562),maoming=coast(608,722))
baseline = 'a48e3492e88d1fe8fbafc9f78f44ee69b4ddff0b'
assert shore['maoming']['edge'][0][1] - shore['maoming']['edge'][-1][1] >= 20
estuary = {'head':(741,775), 'channel':(745,787), 'island':(754,805),
           'mouth':(760,826), 'offshore':(725,867)}
for name,(x,y) in estuary.items():
    assert bool(land[y//2*676+x//2]) == (name in ('head','island')), name
basins = {}
for label,x,y in [('sakon_nakhon',219,955),('khorat',221,992),
                  ('phu_phan_west',224,964),('phu_phan_east',248,968)]:
    h = dem[y*1352+x]
    assert land[y//2*676+x//2] and (h>400 if label.startswith('phu') else 0<h<200)
    basins[label] = [x,y,h]

prev = json.loads(subprocess.check_output(['git','show',baseline+':game/map-relief.js'],
                  cwd=repo).split(b'=',1)[1].strip(b' ;\n'))
earlier = bytes(v>>6 for v in base64.b64decode(prev['runs']) for _ in range((v&63)+1))
def island(grid,x,y):
    todo = [y//2*676+x//2]
    points = set()
    while todo:
        i = todo.pop()
        if grid[i] and i not in points:
            points.add(i)
            todo.extend((i-1,i+1,i-676,i+676))
    return points

before = island(earlier,1136,704)
after = island(land,1148,712)
assert before and {i+4*676+6 for i in before} == after
def width(grid,y):
    row = grid[y//2*676:y//2*676+676]
    west = max(x for x in range(948,1092,2) if row[x//2])
    east = min(x for x in range(1100,1200,2) if row[x//2])
    return east-west-2
strait = [[y,width(earlier,y),width(land,y)] for y in range(680,737,8)]
assert all(new>old for _,old,new in strait)
old = subprocess.check_output(['git','show',baseline+':game/config/route-geometry.json'],cwd=repo)
previous = json.loads(old)['routes']
current = json.loads((game/'config/route-geometry.json').read_bytes())['routes']
assert len(previous)==513 and all(current[k]==row for k,row in previous.items())
new = sorted(current.keys()-previous.keys())
assert new==['fengyi:hedong:pujin:land','nanjun:xiangyang:dangyang:land']
checks = {}
for path in sorted((game/'data/campaigns').glob('*.json')):
    if path.name=='index.json':
        continue
    campaign = json.loads(path.read_bytes())
    roads = {r['id']:r for r in campaign['travel_routes']}
    checks[path.stem] = []
    for key in new:
        road = roads[key]
        assert any(c['draw']==road['draw'] for c in campaign['regional_roads'])
        assert not road.get('transit_variants')
        checks[path.stem].append([road['distance_km'],road['days']])
assert len(checks)==29 and all(r==[[143,5],[225.9,8]] for r in checks.values())
print(json.dumps(dict(metres=heights, shoreline=shore, estuary=estuary, isan=basins,
    taiwan_cells=len(after), strait_y_before_after=strait, leizhou_south_cell_y=tip, section_x580=crossing, unchanged=len(previous),
    previous_sha256=hashlib.sha256(old).hexdigest(), new=new, campaigns=checks),indent=1))

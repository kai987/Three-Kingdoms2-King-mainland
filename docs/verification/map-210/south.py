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
              north_vietnam=(315,841), hainan=(570,962))
heights = {}
for name,(x,y) in {**plain,**spines}.items():
    assert land[(y//2)*676+x//2],name
    h = dem[y*1352+x]
    assert (h<150 if name in plain else h>400), (name,h)
    heights[name] = [x,y,h]
# Pixel coordinates were sampled separately from the user's 2048 x 1035
# reference. Use one isotropic transform for shore, estuary and island.
controls = {'hepu':(1238,343), 'gaoliang':(1515,414), 'leizhou_w':(1379,449),
            'leizhou_e':(1445,466), 'xuwen':(1438,566), 'pearl_head':(1816,168),
            'pearl_west':(1796,313), 'pearl_east':(1870,208), 'beibu':(1101,426),
            'hainan_w':(1245,726), 'hainan_e':(1546,643), 'hainan_s':(1364,841),
            'hainan_n':(1505,582)}
def ground(x,y):
    return bool(land[y//2*676+x//2])

def distance(grid,x,y):
    edges = []
    for u in range(int(x)//2*2-64,int(x)+64,2):
        for v in range(int(y)//2*2-64,min(1024,int(y)+64),2):
            k=v//2*676+u//2
            if bool(grid[k])!=bool(grid[k+1]):
                edges.append((u+2,v+1))
            if v<1022 and bool(grid[k])!=bool(grid[k+676]):
                edges.append((u+1,v+2))
    return round(min(((u-x)**2+(v-y)**2)**.5 for u,v in edges),2)

# Flood along water cells only. In particular the Han and Yangtze must
# connect to the same sea outlet without crossing any dry bank or port.
cells = json.loads((data/'atlas-water.json').read_bytes())['spans']
inland = {k for i,n in cells for k in range(i,i+n)}
def bucket(x,y):
    return y//2*676+x//2
def basin(samples):
    todo = [bucket(*samples[0])]
    visited = set()
    while todo:
        i = todo.pop()
        if i not in inland or i in visited:
            continue
        visited.add(i)
        for d in (-677,-676,-675,-1,1,675,676,677):
            if abs((i+d)%676-i%676)<=1:
                todo.append(i+d)
    assert all(bucket(x,y) in visited for x,y in samples)
    outlets = [[i%676*2,i//676*2] for i in sorted(visited)
               if any(not land[i+d] for d in (1,-1,676,-676)
                      if 0<=i+d<len(land) and abs((i+d)%676-i%676)<=1)]
    assert outlets
    return dict(points=samples, wet_cells=len(visited), outlets=outlets)

basin_checks = {
    'yellow':basin([(292,278),(428,112),(648,187),(624,301),(710,316),(964,199),(980,186)]),
    'yangtze_han':basin([(335,602),(491,578),(737,525),(845,525),(421,439),(710,426),
                         (968,502),(1145,427)]),
    'hai':basin([(956,135),(975,144),(982,151),(900,109),(809,56),(923,62),
                 (948,92),(867,130),(930,154),(797,167),(844,198),(807,244)]),
    'luan':basin([(921,15),(988,28),(1010,70),(1043,119)]),
    'huai':basin([(802,422),(782,366),(894,392),(961,376),(1053,367)]),
    'pearl':basin([(611,793),(736,794)])}
# Two disjoint components cannot share an outlet cell. A spurious
# connection anywhere upstream would make their outlet sets identical.
outlets = [tuple(map(tuple,r['outlets'])) for r in basin_checks.values()]
assert len(set(outlets)) == len(outlets)
for key,x,y in [('hai',984,152),('huai',1096,356),('luan',1058,126)]:
    assert any(abs(x-u)<=4 and abs(y-v)<=4 for u,v in basin_checks[key]['outlets'])
assert any(x>1138 for x,y in basin_checks['yangtze_han']['outlets'])
assert any(x>976 and y<200 for x,y in basin_checks['yellow']['outlets'])
prior = json.loads(subprocess.check_output(['git','show','6bc9b6bc4db23d78575d66e4941aa1bb74a5e437:game/map-relief.js'],
                  cwd=repo).split(b'=',1)[1].strip(b' ;\n'))
first = bytes(v>>6 for v in base64.b64decode(prior['runs']) for _ in range((v&63)+1))
shore={}
for name,(u,v) in controls.items():
    x,y=round(588+(u-1379)*.352,2),round(949+(v-691)*.352,2)
    shore[name]=[u,v,x,y,distance(first,x,y),distance(land,x,y)]
    assert shore[name][-1]<=4, (name,shore[name])
assert sum(row[-1] for row in shore.values())<sum(row[-2] for row in shore.values())
tip=max(y for y in range(852,912,2) if ground(598,y))
assert tip==904 and all(not ground(x,y) for x in range(550,640,2) for y in (906,908,910))
crossing=[(y,ground(598,y)) for y in range(854,929,2)]
assert all(ground(600,y) and not ground(580,y) and not ground(632,y) for y in range(860,900,2))
ryukyu={'yaeyama':(1218,704),'miyako':(1242,696),'okinawa':(1290,660),'amami':(1324,616)}
for name,(x,y) in ryukyu.items():
    assert ground(x,y) and not first[y//2*676+x//2],name
baseline = 'a48e3492e88d1fe8fbafc9f78f44ee69b4ddff0b'
estuary = {'head':(739,754), 'channel':(743,779), 'island':(752,804),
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
print(json.dumps(dict(metres=heights, waterways=basin_checks, shoreline=shore, estuary=estuary, isan=basins,
    taiwan_cells=len(after), strait_y_before_after=strait, leizhou_south_cell_y=tip, section_x598=crossing, ryukyu=ryukyu, unchanged=len(previous),
    previous_sha256=hashlib.sha256(old).hexdigest(), new=new, campaigns=checks),indent=1))

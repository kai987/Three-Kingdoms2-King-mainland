"""Independent measurements from browser geometry and the full-resolution master tiles."""
import json
import math
import re
import sys
from functools import cache
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

root = Path('build/m320')
folder = next((p for p in sys.argv[1:] if not p.startswith('--')), 'current')
assets = root/'base' if folder in ('pilot','second') else Path('game')
water = np.empty((14400,14976), bool)
for i in range(6):
    for j in range(6):
        path = assets/f'assets/map-detail/eqc-{i}-{j}.webp'
        with Image.open(path) as im:
            r,g,b = np.asarray(im, dtype=np.int16)[1:-1,1:-1].transpose(2,0,1)
        water[2400*j:2400*(j+1),2496*i:2496*(i+1)] = (b-r > 31) & (g-r > 15)


def load(path):
    return json.loads((root/path).read_bytes())


def surface(x,y,projection):
    if projection == 'laea':
        # Inverse Lambert projection of the same master used to render both charts.
        lon,lat = 111.25,math.radians(28.7)
        x,y = (x-676)/(6371.009*.301),(512-y)/(6371.009*.301)
        t = x*x+y*y
        a,b = 1-t/2,np.sqrt(1-t/4)
        u = lon+np.degrees(np.arctan2(x*b,a*math.cos(lat)-y*b*math.sin(lat)))
        v = np.degrees(np.arcsin(a*math.sin(lat)+y*b*math.cos(lat)))
        x,y = np.round((u-72)*26,3),np.round((50-v)*30,3)
    return water[np.floor(y*8).astype(int),np.floor(x*8).astype(int)]


@cache
def deck(d,projection):
    pts = np.asarray([list(map(float,s.split())) for s in d.split('L')])
    t = np.r_[0.,np.linalg.norm(np.diff(pts,axis=0),axis=1).cumsum()]
    length = t[-1]
    n = max(1,math.ceil(length*50))
    step = length/n
    samples = (np.arange(n)+.5)*step
    hits = np.flatnonzero(surface(*(np.interp(samples,t,v) for v in pts.T),projection))
    dry = length-step*len(hits)
    head = max(hits[0]*step,(n-1-hits[-1])*step) if hits.size else length
    return (length,dry,head,int(not hits.size),tuple(pts[0]),tuple(pts[-1]))


@cache
def road(line):
    paths = []
    for op,tokens in re.findall(r'([MLQ])([^MLQ]+)',line):
        points = np.array(tokens.split(),dtype=float)
        end = points[-2:]
        if op != 'M':
            ctrl = points[:2] if op == 'Q' else (start+end)*.5
            n = max(1,math.ceil((math.dist(ctrl,start)+math.dist(ctrl,end))*10))
            t = (np.arange(n+1)/n)[:,None]
            paths.append((1-t)**2*start+2*t*(1-t)*ctrl+t*t*end)
        start = end
    return np.concatenate(paths) if paths else np.empty((0,2))


@cache
def measure(lines,streets,projection):
    ds = [deck(line,projection) for line in lines.split('M')[1:]]
    total,dry,tip,empty,a,b = zip(*ds)
    # Measure against the actual visible graph, including local quadratic arcs.
    roads = cKDTree(np.concatenate([road(d) for d in streets]))
    delta = roads.query(a+b)[0]
    return dict(count=len(ds),length=round(float(sum(total)),3),on_land=round(float(sum(dry)),3),
                dry_spans=sum(empty),long_landings=sum(int(v>.5) for v in tip),
                max_land=round(float(max(tip)),4),max_road_gap=round(float(max(delta)),4))


# Independently sample at pixel centres. No fitted normals, search candidates
# or downsampled game mask enter this measurement.
@cache
def bearing(d,projection,radius=4):
    grid = np.arange(-8*radius,8*radius+1)+.5
    length,_,_,_,a,b = deck(d,projection)
    x,y = (np.array(a)+b)/2
    X,Y = np.meshgrid((grid+round(8*x))/8,(grid+round(8*y))/8)
    w = surface(X,Y,projection)*np.maximum(0,1-((X-x)**2+(Y-y)**2)/radius**2)
    if w.sum() < 1:
        return None
    X -= np.average(X,weights=w)
    Y -= np.average(Y,weights=w)
    A,B,C = (w*X*X).sum(),(w*Y*Y).sum(),(w*X*Y).sum()
    if A+B==0 or math.hypot(A-B,2*C)<.12*(A+B):
        return None
    axis = math.atan2(2*C,A-B)/2
    direction = math.atan2(b[1]-a[1],b[0]-a[0])
    angle = math.degrees(math.acos(abs(math.cos(direction-axis))))
    return angle,length,x,y


@cache
def assessment(lines,streets,projection):
    result = measure(lines,streets,projection)
    clear = [v for line in lines.split('M')[1:] if (v:=bearing(line,projection))]
    near = sum(int(a>=75) for a,*_ in clear)
    residual = [[round(float(v),3) for v in row] for row in clear if row[0]<45 and row[1]>=5]
    return dict(result,clear=len(clear),uncertain=result['count']-len(clear),near=near,
                median=round(float(np.median([a for a,*_ in clear])),2) if clear else None,
                parallel=len(residual),locations=residual)


def validate(data):
    assert data['max_road_gap']<=.5 and data['max_land']<=.5, data
    assert data['dry_spans']==data['long_landings']==0, data


# Supplemental inspection only. Never promote an unresolved bearing
# to the primary sample using a larger radius.
if '--confluences' in sys.argv:
    data = load(folder+'/mainland208-10-1.json')
    print('近城','中點X','中點Y','橋長','最長上岸','半徑6夾角','半徑8夾角','橋面',sep='\t')
    for line in data['close'].split('M')[1:]:
        if bearing(line, 'eqc'):
            continue
        length, _, tip, _, a, b = deck(line, 'eqc')
        point = (np.array(a)+b)/2
        city = min(data['cities'], key=lambda c:math.dist(point,c[1]))[0]
        angles = [bearing(line, 'eqc', r) for r in (6,8)]
        print(city, *np.round(point,3), round(length,3), round(tip,3),
              *(round(v[0],2) if v else '?' for v in angles), line, sep='\t')
    sys.exit()

if '--wide' in sys.argv:
    seen = set()
    for f in sorted((root/folder).glob('*.json')):
        data = json.loads(f.read_bytes())
        proj = data['projection']
        for line in data['close'].split('M')[1:]:
            key = proj,min(line,'L'.join(reversed(line.split('L'))))
            if key in seen:
                continue
            seen.add(key)
            length,_,_,_,a,b = deck(line,proj)
            if length<5 or bearing(line,proj):
                continue
            point = (np.array(a)+b)/2
            city = min(data['cities'],key=lambda c:math.dist(point,c[1]))[0]
            def angle(r):
                sample = bearing(line,proj,r)
                return round(sample[0],2) if sample else '?'
            print(f.stem,city,round(length,3),angle(6),angle(8),line)
    sys.exit()


results, unpaired, seen = {}, [], set()
for f in sorted((root/'before').glob('*.json')):
    path = root/folder/f.name
    if not path.exists():
        unpaired.append([f.stem, 'missing'])
        continue
    prev, now = json.loads(f.read_bytes()),json.loads(path.read_bytes())
    for key in ('projection','ids'):
        if prev[key]!=now[key]:
            unpaired.append([f.stem, key])
    if [c[0] for c in prev['cities']] != [c[0] for c in now['cities']]:
        unpaired.append([f.stem,'cities'])
    for category in ('roads', 'water', 'arrows'):
        if len(prev[category]) != len(now[category]):
            unpaired.append([f.stem, category])
    seen.update(now['ids'])
    fit = assessment(now['close'],tuple(now['trails']),now['projection'])
    moved = sum(math.dist(a[1],b[1])>.002 for a,b in zip(prev['cities'],now['cities']))
    results[f.stem] = dict(fit, changed=moved, before_roads=len(prev['roads']),after_roads=len(now['roads']),
        before_water=len(prev['water']), after_water=len(now['water']))
catalog = load('paths.json')
assert seen <= catalog.keys()
reserve = {r['key']:assessment(r['close'],(r['stroke'],),'eqc') for r in load('reserve.json')}
missing = sorted(catalog.keys()-seen)
assert set(missing)=={i for r in load('reserve.json') for i in r['ids'] if i not in seen}
print(json.dumps(dict(registered=len(catalog),visible=len(seen),inactive=missing,unpaired=unpaired,reserve=reserve))[:-1]+', "openings": {')
print(',\n'.join(' '+json.dumps(k)+': '+json.dumps(v) for k,v in results.items()))
print('}}')
assert not unpaired and len(results)==90, unpaired
for m in [*results.values(),*reserve.values()]:
    validate(m)
    assert not m['parallel'], m

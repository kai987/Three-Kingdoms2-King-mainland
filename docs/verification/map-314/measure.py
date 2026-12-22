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

root = Path('build/m314')
water = np.empty((14400,14976), bool)
for i in range(6):
    for j in range(6):
        path = Path(f'game/assets/map-detail/eqc-{i}-{j}.webp')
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
    return np.concatenate(paths)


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
if '--wide' in sys.argv:
    seen = set()
    for f in sorted((root/'current').glob('*.json')):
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

folder_name = 'first-scan/current' if '--first' in sys.argv else 'current'
report,seen = {},set()
for f in sorted((root/'before').glob('*.json')):
    old,now = (load(folder+'/'+f.name) for folder in ['before',folder_name])
    seen.update(old['ids'])
    proj = old['projection']
    # The intermediate comparison holds the old close-up geometry fixed
    # across zoom levels. The second step changes the approaches.
    row = dict(atlas=assessment(old['atlas'],tuple(old['roads']),proj),
               close=assessment(old['close'],tuple(old['trails']),proj),
               shared=assessment(now['close'],tuple(now['trails']),proj))
    report[f.stem] = row
catalog = load('paths.json')
assert seen <= catalog.keys()
result = {'registered':len(catalog),'visible_ids':len(seen),'inactive':sorted(catalog.keys()-seen),
          'unpaired':[],'openings':report,'reserve':{}}
for route in load('reserve.json'):
    only = sorted(set(route['ids']) - seen)
    result['reserve'][route['key']] = dict(inactive=only,
        shared=assessment(route['close'],(route['stroke'],),'eqc'))
assert set(result['inactive'])=={i for data in result['reserve'].values() for i in data['inactive']}
# One line per opening keeps changes to the comparison reviewable.
header = {k:v for k,v in result.items() if k!='openings'}
print(json.dumps(header)[:-1]+', "openings": {')
print(',\n'.join(' '+json.dumps(name)+': '+json.dumps(row) for name,row in report.items()))
print('}}')
assert len(report)==90
for row in result['reserve'].values():
    validate(row['shared'])
for name,row in report.items():
    m = row['shared']
    validate(m)
    for key in ('close','atlas'):
        prior = row[key]
        assert m['near']*prior['clear']>prior['near']*m['clear'],(name,key,m)
        assert m['parallel']<prior['parallel'],(name,key,m)

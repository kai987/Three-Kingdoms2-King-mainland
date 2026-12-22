"""Independent measurements from browser geometry and the full-resolution master tiles."""
import json
import math
import re
from functools import cache
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

root = Path('build/m313')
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


report,seen = {},set()
for f in sorted((root/'before').glob('*.json')):
    old,now,stages = (load(folder+'/'+f.name) for folder in ['before','current','stages'])
    seen.update(old['ids'])
    proj = old['projection']
    row = dict(original=measure(''.join(old['bridges']),tuple(old['trails']),proj),
               trimmed=measure(stages['trimmed'],tuple(old['trails']),proj),
               close=measure(now['close'],tuple(now['trails']),proj),
               atlas=measure(now['atlas'],tuple(now['roads']),proj))
    report[f.stem] = row
catalog = load('paths.json')
assert seen <= catalog.keys()
result = {'registered':len(catalog),'visible_ids':len(seen),'inactive':sorted(catalog.keys()-seen),
          'unpaired':[],'openings':report}
result['reserve'] = {}
for route in load('reserve.json'):
    only = sorted(set(route['ids']) - seen)
    data = dict(inactive=only,
                atlas=measure(route['atlas'],(route['d'],),'eqc'),
                close=measure(route['close'],(route['stroke'],),'eqc'))
    result['reserve'][route['key']] = data
    for view in ['atlas','close']:
        assert data[view]['max_road_gap']<=.5 and data[view]['max_land']<=.5,(route['key'],view,data)
assert set(result['inactive'])=={i for data in result['reserve'].values() for i in data['inactive']}
print(json.dumps(result,indent=1))
assert len(report)==90
for name,row in report.items():
    for key in ['atlas','close']:
        m=row[key]
        assert m['max_road_gap']<=.5 and m['on_land']<row['original']['on_land'],(name,key,m)
        assert m['long_landings']==m['dry_spans']==0,(name,key,m)

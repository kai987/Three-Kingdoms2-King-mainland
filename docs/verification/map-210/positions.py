"""Compare display anchors with an inverse of the fixed regional projection.
Distance is in world units. Campaign sites also control the fitted mainland warp.
"""
import json
import math
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.interpolate import RBFInterpolator
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'game'))
from build_regional_relief import GAME, SKIP, TIES
from build_atlas_water import surface, W

campaigns = GAME/'data/campaigns'
catalog = json.loads((campaigns/'200-01.json').read_bytes())
old = {t['id']: t['position'] for t in catalog['cities']}
geo = catalog['city_coordinates']
names = json.loads((campaigns/'index.json').read_bytes())['catalogs']
for name in names:
    sample = json.loads((GAME/'data'/name).read_bytes())
    assert old == {t['id']: t['position'] for t in sample['cities']}, name
    assert geo == sample['city_coordinates'], name

script = """
require('./game/map-registration.js');
const data=require('./game/data/campaigns/200-01.json');
console.log(JSON.stringify(Object.fromEntries(data.cities.map(c=>[c.id,GameMapRegistration.position(c)]))));
"""
new = json.loads(subprocess.check_output(['node','-e',script],cwd=ROOT))
ties = np.array([(*xy,*geo[k]) for k,xy in old.items() if k not in SKIP]+TIES)
warp = RBFInterpolator(ties[:,:2],ties[:,2:],smoothing=510)
y,x = np.mgrid[:1024:2,:1352:2]
xy = np.column_stack((x.ravel(),y.ravel()))
tree = cKDTree(warp(xy))
islands = {'yizhou': (1155,719,120.97,23.75,32,33,.33),
           'zhuya': (588,911,110,20,42,44,0),
           'luzon': (1140,920,121,18.6,29,25,.09)}

def project(key):
    if key in islands:
        cx,cy,e,n,sx,sy,tilt = islands[key]
        lon,lat = geo[key]
        dy = (n-lat)*sy
        return [round(cx+(lon-e)*sx-tilt*dy),round(cy+dy)]
    return xy[tree.query(geo[key])[1]].tolist()

# Compare the prior display, after fitting the unchanged campaign coordinates.
old = {row['id']:row['after'] for row in json.loads(
    (Path(__file__).parent.parent/'map-29/positions.json').read_bytes())['sites']}
sea,_ = surface()
water = set()
for start,n in json.loads((GAME/'map-source/atlas-water.json').read_bytes())['spans']:
    water.update(range(start,start+n))
wet = sea | water
summary = {'campaigns':len(names),'matched':len(new.keys()&geo.keys()),
           'unmatched':sorted(new.keys()-geo.keys()),'changed':sum(new[k]!=old[k] for k in new)}
rows = []
for key in sorted(new):
    target = project(key)
    errors = [round(math.dist(p,target),2) for p in (old[key],new[key])]
    x,y = new[key]
    assert 0<=x<1352 and 0<=y<1024 and (y//2*W+x//2) not in wet, key
    assert min(math.dist(new[key],v) for k,v in new.items() if key!=k)>=26, key
    rows.append(dict(id=key,reference=geo[key],target=target,before=old[key],after=new[key],errors=errors))
for j,label in enumerate(['before','after']):
    residual = [row['errors'][j] for row in rows]
    summary[label] = dict(mean=round(np.mean(residual),2),max=max(residual),over15=sum(v>15 for v in residual))
summary['spacing'] = min(math.dist(v,u) for i,v in new.items() for j,u in new.items() if i!=j)
assert summary['after']['mean']<summary['before']['mean']
assert len(names)==29 and summary['matched']==158
print(json.dumps(dict(summary=summary,sites=rows),ensure_ascii=False,indent=1))

"""Check the installed dry and wet strokes, masks and underlying seasonal tiles independently."""
from pathlib import Path
from hashlib import sha256
import json
import math
import sys

import cv2
from PIL import Image
import numpy as np
import rasterio

OUT = Path('docs/verification/frontier-seats')
ROOT = Path('game/assets/map-426')
survey = json.loads((OUT/'survey.json').read_text())
text = Path('game/map-survey-view.js').read_text().split(' const chencang=')[1].split(';')[0]
assert sha256(text.encode()).hexdigest() == survey['road_sha256']
a,b,road,_ = json.loads(text)
file=json.loads(Path('gis/map-contract.json').read_text())['survey']['shuRoads']
feature,=json.loads(Path(file).read_text())['features']
assert feature['properties']['source_sha256']==survey['road_sha256']
assert feature['geometry']['coordinates']==[[round(x/26+72,8),round(50-y/30,8)] for x,y in road[0][1]]
crossings = [p for wet,p in road if wet]
assert crossings==survey['ferries']==[]
raw = Path('game/map-gis-data.js').read_text().split('GameGISData=')[1].rstrip(';\n')
gis = json.loads(raw)
assert len(gis['dates'])==30
for date,entry in gis['dates'].items():
    assert entry['sites'][a][0]==road[0][1][0] and entry['sites'][b][0]==road[-1][1][-1]
    pairs = {frozenset(gis['roads'][i][:2]) for i in entry['roads']}
    chain = ['wudu','hanzhong','jiameng','zitong','fuxian','guanghan','shujun']
    assert all(frozenset(edge) in pairs for edge in zip(chain,chain[1:])),date

with rasterio.open('docs/verification/map-554/water.tif') as f:
    mask=f.read(1)
    for path in ('docs/verification/map-564/guangxin.tif','docs/verification/punjab/punjab.tif'):
        with rasterio.open(path) as src:
            i,j=f.index(*src.xy(0,0))
            mask[i:i+src.height,j:j+src.width]=src.read(1)
cv2.floodFill(mask,None,(519,10800),2,flags=4)
# Fixed Wei valley witnesses on the north of the branch, from the baseline.
wei=[(898,462.375),(912,463.9375),(920,466.125),(930,466.25),(945,468.5625)]
assert all(mask[int((y+300)*8),int((x+312)*8)]==2 for x,y in wei)
samples=[]
counts=[0,0]
for medium,pts in road:
    for p,q in zip(pts,pts[1:]):
        # Reconstruct all intervals between raster boundaries, including short bank contacts.
        cuts={0.,1.}
        for start,end in zip(p,q):
            for i in range(math.floor(8*min(start,end))+1,math.ceil(8*max(start,end))):
                cuts.add((i/8-start)/(end-start))
        cuts=sorted(cuts)
        for lo,hi in zip(cuts,cuts[1:]):
            if (hi-lo)*math.dist(p,q)<1e-8:
                continue
            x,y=(v+(w-v)*(lo+hi)*.5 for v,w in zip(p,q))
            pixel=int(mask[math.floor((y+300)*8),math.floor((x+312)*8)])
            assert pixel==medium*2,(medium,x,y,pixel)
            counts[medium]+=1
            samples.append((x,y))
print('Dry and sea-connected wet intervals', counts,flush=True)
del mask

# Compare the source tiles with the road layer switched off (no recomposition).
panels={}
for season in ['spring','summer','autumn','winter']:
    for panel,r,ox,oy in [('detail',16,780,450),('world',3,0,0),('expanded',3,-312,-300)]:
        base=ROOT/('' if season=='autumn' else season)
        paths=[base/(name+'.webp') for name in (('eqc-5-3','eqc-6-3') if panel=='detail' else [panel])]
        grids=[]
        for path in paths:
            with Image.open(path) as im:
                if panel=='detail':
                    crop=im.crop((1,1,2497,2401))
                else:
                    crop=im.crop(((780-ox)*r,(450-oy)*r,(1092-ox)*r,(600-oy)*r))
                grids.append(np.asarray(crop,dtype='i2'))
        red,green,blue=np.hstack(grids).transpose(2,0,1)
        wet=((blue>red+21)&(green>red+16)).astype('u1')
        labels=cv2.connectedComponents(wet,connectivity=4)[1]
        x,y=np.floor((np.array(wei)-[780,450])*r).astype(int).T
        components=labels[y,x]
        assert components[0] and len(set(components))==1,(season,panel,components)
        x,y=np.floor((np.array(samples)-[780,450])*r).astype(int).T
        # Forest shade in the summer art also passes the delta-from-red
        # test. Keep this count and check cyan separately from green.
        candidates=int(wet[y,x].sum())
        hits=int((wet[y,x] & (blue[y,x]+15>=green[y,x])).sum())
        print(season,panel,'water contacts in decoded artwork',hits, flush=True)
        assert hits==0
        panels[season+'-'+panel]=dict(sha256={str(p):sha256(p.read_bytes()).hexdigest() for p in paths},
                                       dry=len(samples),blue_green=candidates,contacts=hits,wei_connected=True)
result=json.dumps(dict(intervals=counts,wei=wei,panels=panels),indent=2)+'\n'
if '--write' in sys.argv:
    (OUT/'water.json').write_text(result)
else:
    assert (OUT/'water.json').read_text()==result

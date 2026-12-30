"""Audit installed coordinates against unedited masks, without drawing a road."""
import json
from hashlib import sha256
from math import dist,floor,ceil
from pathlib import Path
from collections import Counter
import cv2
import numpy as np
import rasterio
from PIL import Image

OUT=Path('docs/verification/historic-roads')
geo=json.loads((OUT/'survey.json').read_text())
payload=Path('game/map-road-survey.js').read_text().split('=',1)[1].strip(';\n')
assert sha256(payload.encode()).hexdigest()==geo['sha256']
data=json.loads(payload)
gis=json.loads(Path('game/map-gis-data.js').read_text().split('=',1)[1].strip(';\n'))
masks=[p for p in geo['inputs'] if p.endswith('.tif')]
for p in [*masks,'game/map-gis-data.js']:
    assert sha256(Path(p).read_bytes()).hexdigest()==geo['inputs'][p]
with rasterio.open(masks[0]) as src:
    mask=src.read(1)
    for name in masks[1:]:
        with rasterio.open(name) as area:
            y,x=src.index(*area.xy(0,0))
            mask[y:y+area.height,x:x+area.width]=area.read(1)
cv2.floodFill(mask,None,(519,10800),2,flags=4)
counts=Counter()
spans=[]


def inspect(name,parts):
    for index,(wet,points) in enumerate(parts):
        if index:
            assert parts[index-1][1][-1]==points[0] and parts[index-1][0]!=wet
        samples=[]
        for a,b in zip(points,points[1:]):
            cuts={0.,1.}
            for x,y in zip(a,b):
                cuts.update((i/8-x)/(y-x) for i in range(floor(min(x,y)*8)+1,ceil(max(x,y)*8)))
            times=sorted(cuts)
            for lo,hi in zip(times,times[1:]):
                if dist(a,b)*(hi-lo)<1e-8:
                    continue
                x,y=[u+(v-u)*(lo+hi)/2 for u,v in zip(a,b)]
                hit=int(mask[floor((y+300)*8),floor((x+312)*8)])
                assert bool(hit)==bool(wet),(name,x,y,hit)
                counts[('dry','inland','sea_connected')[hit]]+=1
                samples.append((x,y,hit))
        if wet and name!='ruxu':
            x,y,zone=samples[len(samples)//2]
            spans.append(dict(name=name,center=[round(x,5),round(y,5)],to_sea=zone==2,
                              kind='bridge' if dist(points[0],points[-1])<1.1 else 'ferry'))
        if wet and name=='ruxu':
            assert all(i==2 for _,_,i in samples)


for key,(a,b,parts,_) in data['roads'].items():
    for epoch in gis['dates'].values():
        for k,pin in ((a,parts[0][1][0]),(b,parts[-1][1][-1])):
            if k in epoch['sites']:
                assert pin==epoch['sites'][k][0],(key,k,pin)
    inspect(key,parts)
ru=data['ruxu']
assert ru['bank']==ru['access'][0][1][-1] and ru['berth']==ru['line'][0]
assert ru['line'][-1]==gis['paths']['968,502:1050,401'][1][ru['join']]
inspect('ruxu',ru['access']+[[1,ru['pier']+ru['line'][1:]]])
print(counts,spans,flush=True)
del mask
# Locate a continuous water patch crossing a radius around each bank in the
# installed artwork. No overlays, antialias compositing or image editing.
panels={}
for season in ('spring','summer','autumn','winter'):
    root=Path('game/assets/map-426')/('' if season=='autumn' else season)
    for panel,res,ox,oy in [('detail',16,0,0),('world',3,0,0),('expanded',3,-312,-300)]:
        groups={}
        for i,span in enumerate(spans):
            x,y=span['center']
            if x<0 or y<0:
                if panel!='expanded':
                    continue
            if panel=='detail':
                tx,ty=int(x//156),int(y//150)
                name=f'eqc-{tx}-{ty}'
                u,v=int((x-156*tx)*res+1),int((y-150*ty)*res+1)
            else:
                name=panel
                u,v=int((x-ox)*res),int((y-oy)*res)
            groups.setdefault(name,[]).append((i,u,v))
        checks={}
        for name,locations in groups.items():
            path=root/(name+'.webp')
            with Image.open(path) as im:
                for i,u,v in locations:
                    r=2*res
                    red,green,blue=np.array(im.crop((u-r,v-r,u+r+1,v+r+1)),dtype='i2').transpose(2,0,1)[:3]
                    water=((blue>red+21)&(green>red+16)&(blue+15>=green)).astype('u1')
                    labels=cv2.connectedComponents(water,connectivity=4)[1]
                    # Nearest water to the cut must extend beyond it on two sides.
                    mid=labels[r-1:r+2,r-1:r+2]
                    ok=False
                    for k in set(mid.ravel())-{0}:
                        yy,xx=np.where(labels==k)
                        ok |= bool((xx.min()<=r-res and xx.max()>=r+res) or
                                   (yy.min()<=r-res and yy.max()>=r+res))
                    checks[i]=ok
        panels[season+'-'+panel]=dict(checked=len(checks),unresolved=[i for i in sorted(checks) if not checks[i]],
            hashes={key:sha256((root/(key+'.webp')).read_bytes()).hexdigest() for key in groups})
        print(season,panel,panels[season+'-'+panel]['unresolved'],flush=True)
assert all(not p['unresolved'] for p in panels.values()),panels
assert all(s['to_sea'] or s['name'].startswith('dunhuang:') for s in spans)
(OUT/'water.json').write_text(json.dumps(dict(intervals=counts,crossings=spans,panels=panels),indent=2)+'\n')

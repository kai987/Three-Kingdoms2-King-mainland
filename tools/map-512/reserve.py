"""Rasterise the registered positions before selecting a landscape brush.
All bands cover the full extent, including the 5.10 north and west margins.
Distances are offline terrain inputs. No icons or road ink go into the terrain.
"""
from pathlib import Path
import json, sys
from sites import city_positions
import numpy as np
import cv2
cv2.setNumThreads(1)
z=Path('build/m512')
def load(name,var):
    return json.loads(Path('game/map-'+name+'-data.js').read_text().split('globalThis.'+var+'=')[1].strip()[:-1])
data=load('gis','GameGISData')
# The shared terrain can reserve only permanent roads. Each dated network
# adds its own soft verge at render time. Keep the original mode for 5.12.
permanent='--permanent' in sys.argv
if permanent:
    fixed=set.intersection(*(set(e['roads']) for e in data['dates'].values()))
    data['roads']=[r for i,r in enumerate(data['roads']) if i in fixed]
rim=load('rim','GameRimData')
H,W=16800,17472
dx,dy=312,300
def xy(p):
    x,y=p
    x,y=round((x+dx)*8-.5),round((y+dy)*8-.5)
    assert 0<=x<W and 0<=y<H,p
    return x,y

def reserve_path(mask,pts,width=1):
    points=np.array([xy(p) for p in pts],np.int32)
    cv2.polylines(mask,[points],False,0,width,cv2.LINE_8)
def surface(name,mask):
    # GIS cells are two output pixels. Store half-pixel distances, truncated
    # outside the apron. Overlap by more than the truncation across strips.
    # Publish only a complete field, preserving any reader's current mapping.
    pending=z/(name+'.part')
    field=np.memmap(pending,np.uint8,'w+',shape=mask.shape)
    for top in range(0,H,400):
        a,b=max(0,top-80),min(H,top+480)
        cut=mask[a:b]
        if cut.min()>0:
            field[top:top+400]=255
        else:
            d=cv2.distanceTransform(cut,cv2.DIST_L2,5)
            field[top:top+400]=np.minimum(255,np.rint(4*d[top-a:top-a+400]))
    field.flush()
    pending.replace(z/(name+'.raw'))
    print(name,'footprint cells',int((mask==0).sum()),flush=True)
    return field

def rim_path(line):
    # Sample the exact quadratic segments in map-rim.js.
    src=np.asarray(line)
    last=src[0]
    pts=[last]
    for i in range(1,len(line)-1):
        p=src[i]
        end=(p+src[i+1])*.5
        n=max(2,int(np.ceil((np.linalg.norm(p-last)+np.linalg.norm(p-end))*8)))
        for t in np.linspace(0,1,n+1)[1:]:
            pts.append((1-t)**2*last+2*t*(1-t)*p+t*t*end)
        last=end
    pts.append(src[-1])
    return pts

roads=np.ones((H,W),'u1')
nodes=np.ones_like(roads)
# Conditional works never burn a canal into the base shore.
dry=0
for a,b,parts,pier in data['roads']:
    for wet,pts in parts:
        if not wet:
            reserve_path(roads,pts)
            dry+=1
    if pier:reserve_path(roads,pier)
for _,span,links in data['ferries']:
    for pts in links:reserve_path(roads,pts)
for _,_,pts,crossings in rim['routes']:
    reserve_path(roads,rim_path(pts))
    for ends in crossings:
        for p in ends:cv2.circle(nodes,xy(p),6,0,-1)

widths=dict(outpost=3.0375,normal=5.4,large=6.75,giant=8.1)
def fort(p,tier):
    x,y=xy(p)
    w=round(4*widths.get(tier,3.4))
    # Front courtyard and the gate approaches share the city clearing.
    cv2.ellipse(nodes,(x,y+round(w*.18)),(w,round(w*.82)),0,0,360,0,-1)

sites=set()
count=0
for date,k,tier,pos,cen in city_positions(data):
    fort(cen,tier)
    reserve_path(roads,[pos,cen])
    sites.add((k,tier,*cen))
    count+=1
assert count==sum(len(epoch['sites']) for epoch in data['dates'].values())
for _,tier,x,y in rim['markers']:fort([x,y],tier)
for bank,berth,modes in data['ports'].values():
    radius=22 if set(modes)&{'sea','explore'} else 11
    for p in [bank,berth]:cv2.circle(nodes,xy(p),radius,0,-1)
quays=set()
for span in [p for a,b,parts,pier in data['roads'] for w,p in parts if w]+[s for _,s,_ in data['ferries']]:
    for p in (span[0],span[-1]):
        cv2.circle(nodes,xy(p),8,0,-1)
        quays.add(tuple(p))
if not permanent:assert dry==1091
print('dated sites',count,'footprints',len(sites),'marginal sites',len(rim['markers']),'dry sections',dry,'ports',len(data['ports']),'crossing ends',len(quays))
d=surface('corridors',roads)
del roads
n=surface('clearings',nodes)
del nodes
assert all(d[xy(p)[1],xy(p)[0]]==0 for _,_,parts,_ in data['roads'] for water,pts in parts if not water for p in pts)
assert all(n[xy(p)[1],xy(p)[0]]==0 for p in list(quays)+[s[2:] for s in sites]+[b for b,_,_ in data['ports'].values()])
print('missing path vertices or landing and settlement centres 0')

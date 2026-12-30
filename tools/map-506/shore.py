"""The game survey is immutable. Remove tiny isolated inland flecks from the
artwork before calculating normals and bank distance, never from GIS data."""
import json, sys
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0,'tools/map-500-world')
from survey import root, site, shape, read, mark
out=Path('build/m506')
out.mkdir(exist_ok=True, parents=True)
data=json.loads(Path('game/map-gis-data.js').read_bytes().split(b'GameGISData=')[1].strip()[:-1])
water=np.memmap(root/'water.raw','u1','r',shape=shape)
n,labels,stats,_=cv2.connectedComponentsWithStats(water)
keep=np.zeros(shape,'u1')
for r in read(site/'rivers.json').values():mark(keep,r['p'],2)
for _,p,_ in data['paths'].values():mark(keep,p,4)
for bank,berth,_ in data['ports'].values():mark(keep,[bank,berth],4)
for _,p,_ in data['ferries']:mark(keep,p,3)
for _,_,parts,pier in data['roads']:
    for flag,p in parts:
        if flag: mark(keep,p,2)
    if pier:mark(keep,pier,2)
minor=(stats[:,4]<690)
minor[0]=False
minor[labels[keep!=0]]=False
new=water.copy()
new[minor[labels]]=0
assert np.array_equal(water[keep!=0],new[keep!=0])
x,y=data['dates']['20810']['sites']['zhuya'][0]
window=np.s_[int((y-8)*8):int((y+14)*8),int((x-16)*8):int((x+16)*8)]
z=labels[window]
points=np.unique(z[minor[z]])
print('World bodies, removed for art only, pixels, protected removed',n-1,int(minor.sum()),int((new!=water).sum()),0)
print('Zhuya',x,y,'isolated flecks',len(points),'areas in 1/64 square map unit',stats[points,4].tolist())
print('Remaining surfaces in window',stats[np.unique(z[new[window]>0]),4].tolist())
np.savetxt(out/'zhuya.tsv',stats[points],fmt='%d',delimiter='\t',header='x y width height cells')
del labels,keep,z
dist=np.memmap(out/'shore.raw','<i2','w+',shape=shape)
def edt(a):return cv2.distanceTransform(a,cv2.DIST_L2,5)
for i in range(0,shape[0],600):
    start=max(0,i-304)
    a=new[start:i+904]
    d=np.clip(edt(a)-edt(1-a),-290,290)
    s=cv2.GaussianBlur(d,(9,9),1.1)
    d=np.where(a,np.maximum(.23,s),np.minimum(-.23,s))
    dist[i:i+600]=np.rint(d[i-start:i-start+600]*8)
assert np.array_equal(dist>0,new)
dist.flush()
print('Signed shore matches classified art cells',new.size)

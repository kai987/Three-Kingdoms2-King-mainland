"""Rebuild the base shore without the future canal guard bands from Map 5.0."""
import json,sys
from pathlib import Path
import numpy as np, cv2, rasterio
from rasterio.features import rasterize
sys.path.insert(0,'tools/map-500-world')
from survey import shape,site,mark,read,pilots
out=Path('build/m511')
data=json.loads((out/'before/map-gis-data.js').read_text().split('GameGISData=')[1].strip()[:-1])
later=set(read('build/m420/public/atlas.json')['later'])|{'historical_canal_xin'}
mask=np.zeros(shape,'u1')
keep=np.zeros_like(mask)
byname={}
for k,(_,p,event) in data['paths'].items():
    if event in later:
        mark(mask,p,5)
        byname[event]=p
    else:
        mark(keep,p,5)
for bank,berth,modes in data['ports'].values():
    mark(keep,[bank,berth],6)
for r in read(site/'rivers.json').values():mark(keep,r['p'],1)
for _,p,links in data['ferries']:
    for line in [p,*links]:mark(keep,line,3)
for _,_,parts,pier in data['roads']:
    for flag,p in parts:
        if flag:mark(keep,p,3)
    if pier:mark(keep,pier,3)
# Keep all river polygons and the national water surface that existed before
# the old navigation mask was overlaid, including the three painted samples.
with rasterio.open('build/m423/public/national.tif') as src:
    base=(src.read(6)==1).astype('u1')
    rasterize([(f['geometry'],1) for f in read(site/'banks500.geojson')['features']],out=base,transform=src.transform)
for x,y in pilots.values():keep[y*8:y*8+512,x*8:x*8+768]=1
orig=np.memmap('build/m506/shore.raw','<i2','r',shape=shape)
old=np.memmap('build/m426/water.raw','u1','r',shape=shape)
roi=np.s_[:9600,2496:12480]
changed=np.zeros(shape,'u1')
changed[roi]=((orig[roi]>0)&(old[roi]==1)&(mask[roi]>0)&(keep[roi]==0)&(base==0))
assert not changed[keep!=0].any()
del keep,old,base
row=[]
for event,section in byname.items():
    mask.fill(0)
    mark(mask,section,5)
    row.append((event,int((mask&changed).sum())))
print('canals',row)
assert changed[484*8:504*8,1085*8:1109*8].sum()>0
np.savetxt(out/'changes.tsv',np.array(row,dtype=object),fmt='%s',delimiter='\t',header='event\tcells')
new=np.memmap(out/'shore.raw','<i2','w+',shape=shape)
new[:]=orig
y,x=np.where(changed)
panels=set()
# Restrict the difference transform to the affected riverbanks with enough
# surrounding context for the distance clamp and the terrain lighting.
m=orig>0
m[y,x]=False
for i,j in sorted(set(zip(x//256,y//256))):
    l,r=max(i*256-320,0),min(i*256+576,shape[1])
    t,b=max(j*256-320,0),min(j*256+576,shape[0])
    a=m[t:b,l:r].astype('u1')
    def edt(g):return cv2.distanceTransform(g,cv2.DIST_L2,5)
    v=np.clip(edt(a)-edt(1-a),-290,290)
    s=cv2.GaussianBlur(v,(9,9),1.1)
    d=np.rint(8*np.where(a,np.maximum(.23,s),np.minimum(-.23,s)))
    apply=cv2.dilate(changed[t:b,l:r],np.ones((121,121),'u1'))!=0
    z=new[t:b,l:r]
    z[apply]=d[apply]
new.flush()
assert np.array_equal(m,new>0)
ay,ax=np.where((orig!=new)&((abs(orig)<320)|(abs(new)<320)))
for pad in [-12,12]:
    for dy in [-12,12]:
        panels.update(((ay+dy)//1200*12+(ax+pad)//1248).tolist())
(out/'panels.json').write_text(json.dumps(sorted(panels))+'\n')
# The same cell delta is distributed with the GIS database build.
np.savetxt(out/'reclaimed.tsv',np.stack((x,y),axis=1),fmt='%d',delimiter='\t',header='column\trow')
print('water cells reclaimed',len(x),'tiles',sorted(panels))

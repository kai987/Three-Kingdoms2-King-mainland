"""Construct physical river footprints first, route against the resulting land mask."""
from pathlib import Path
import sys
sys.path.insert(1,str(Path('tools/map-424').resolve()))
import channels
channels.OUT=Path('build/m425/public')
channels.OUT.mkdir(parents=True,exist_ok=True)
from roads import *
import shapely as sh
from shapely.affinity import affine_transform
from shapely.geometry import mapping
from rasterio.features import rasterize
from rasterio.transform import from_origin

def surface(points,width):
    # Tapered strips with round joins. Width is measured along the local
    # normal, in atlas units. No conversion from screen/stroke thickness.
    u=np.diff(points,axis=0)
    n=u[:,::-1]*[-1,1]/np.linalg.norm(u,axis=1)[:,None]
    left=n*width[:-1,None]/2
    right=n*width[1:,None]/2
    a,b=points[:-1],points[1:]
    strips=sh.polygons(np.stack([a-left,b-right,b+right,a+left],axis=1))
    disks=sh.buffer(sh.points(points),width/2,quad_segs=16)
    return sh.union_all(np.concatenate([strips,disks]),grid_size=.000001)

def expand():
    records=prepare()
    items={v['id']:v for v in h['items']}
    surfaces=[]
    for key,c in records.items():
        row=items[key]
        profile=[t['base'] for t in c['parts']]
        # The Yellow and the shared downstream reach are split records.
        # Interpolate across their boundaries rather than restarting at 70%.
        if key=='yellowUp':profile[-1]=3.75
        if key=='yellow':profile[0]=3.75
        if key=='shared':profile=[3.,3.45,3.9]
        if key=='hun':profile=[.6125,.74375,.875]
        assert profile[0]<profile[1]<profile[2]
        c['profile']=row['profile']=profile
        for part,w,b in zip(c['parts'],row['widths'],profile):
            part['base']=w['base']=b
            part['width']=w['relative']=round(3*b,6)
        line=LineString([project(*p) for p in row['p']])
        pts=np.asarray(line.coords)
        s=np.r_[0,np.linalg.norm(np.diff(pts,axis=0),axis=1).cumsum()]
        dist=np.unique(np.r_[s,s[-1]*.5])
        pts=np.column_stack([np.interp(dist,s,q) for q in pts.T])
        widths=np.interp(dist/s[-1],[0,.5,1],profile)
        row['faces']={}
        for scale in [1,3]:
            face=surface(pts,widths*scale)
            assert face.is_valid and face.geom_type=='Polygon',key
            geo=affine_transform(face,[1/26,0,0,-1/30,72,50])
            surfaces.append(dict(type='Feature',geometry=mapping(geo),properties=dict(river=key,scale=scale)))
            row['faces'][str(scale)]=[xy(r.coords)for r in [face.simplify(.012).exterior,*face.simplify(.012).interiors]]
            if scale==3:
                rasterize([face],out=wet,transform=from_origin(312,0,.125,-.125),default_value=1)
    save(OUT/'banks425.geojson',dict(type='FeatureCollection',features=surfaces))
    towns={tuple(c['xy']):k for e in d['epochs'] for k,c in e['active'].items()}
    affected=[(p,k) for p,k in towns.items() if cells(wet,p)]
    print('before local bank protection',np.sum((wet==1)&(oldwet==0)),'seats',len(affected))
    protect(affected)

expand()
from raster import write
write()
d['changedSheets']=[k for k,_ in [('overview',None),*grid()] if (OUT/('added-'+k+'.bin')).exists()]
ports()
roads()
for r in d['roads']:
    if r['method']=='4.24':r['method']='4.25'
save(OUT/'water208.json',h)
save(OUT.parent/'inland.json',d)
from deliver import deliver
deliver()

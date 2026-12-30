"""Modern GRWL spatial neighbours. Never impute a historical width in metres."""
from pathlib import Path
import hashlib, math
from statistics import median
import fiona
import numpy as np
from scipy.spatial import cKDTree

def samples(coords):
    # Local equirectangular distances at each segment's latitude.
    xy=np.array(coords)
    delta=np.diff(xy,axis=0)
    lengths=np.hypot(delta[:,0]*np.cos(np.radians(xy[:-1,1])),delta[:,1])*111.2
    arc=np.r_[0,np.cumsum(lengths)]
    u=np.linspace(0,arc[-1],max(3,math.ceil(arc[-1])+1))
    interp=lambda t:np.column_stack([np.interp(t,arc,c) for c in xy.T])
    p=interp(u)
    tangent=interp(u+1.5)-interp(u-1.5)
    tangent[:,0]*=np.cos(np.radians(p[:,1]))
    return p,np.arctan2(tangent[:,1],tangent[:,0]),u/arc[-1]

def measure(features):
    src=Path('build/m422/width.zip')
    assert hashlib.sha256(src.read_bytes()).hexdigest()=='16830e5444d47d6ba74790613533b6a81b4036a15f3ad7a7066241da28f95306'
    points=[]
    with fiona.open('zip://'+str(src)) as grwl:
        for f in grwl.filter(bbox=(84,10,132,50)):
            v=f.properties
            if v['lakeFlag']!=0 or not v['width_med_'] or v['width_med_']<=0:continue
            for coords in ([f.geometry.coordinates] if f.geometry.type=="LineString" else f.geometry.coordinates):
                xy,angle,_=samples(coords)
                points.append(np.column_stack([xy,angle,np.full(len(xy),int(f.id)),np.full(len(xy),v['width_med_'])]))
    pts=np.vstack(points)
    tree=cKDTree(pts[:,:2])
    for a in features.values():
        if not a['rank']:continue
        p,angle,frac=samples(a['p'])
        bins=[{} for _ in range(3)]
        if a['kind']=='river':
            for i,js in enumerate(tree.query_ball_point(p,.029)):
                if not js:continue
                other=pts[js]
                dx,dy=(other[:,:2]-p[i]).T
                dist=np.hypot(dx*math.cos(math.radians(p[i,1])),dy)*111.2
                ok=(dist<=2)&(np.abs(np.cos(angle[i]-other[:,2]))>=math.cos(math.radians(30)))
                if not ok.any():continue
                j=dist[ok].argmin()
                _,_,_,fid,w=other[ok][j]
                bins[min(2,int(frac[i]*3))].setdefault(int(fid),[]).append(w)
        a['widths']=[]
        for j,b in enumerate(bins):
            good=sorted(k for k,v in b.items() if len(v)>=3)
            # Relative cartographic scale. Modern widths are displayed separately.
            a['widths'].append(dict(relative=round(a['rank']*(.7+.15*j),2),ids=good,
                                    modern_m=round(median(b[k][0] for k in good)) if good else None))

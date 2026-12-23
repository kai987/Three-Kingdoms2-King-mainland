"""Plan in the same 1/8-unit cells as the national water raster."""
from common import *
import rasterio, cv2
from scipy import ndimage as nd
from skimage.graph import route_through_array
from shapely.geometry import LineString,Point
from shapely.ops import substring

base=Path('build/m425/public')
out=Path('build/m425/public')
out.mkdir(parents=True,exist_ok=True)
with rasterio.open(base/'national.tif') as src:
    wet=(src.read(6)==1)
cv2.setNumThreads(1)

def project(p):
    return np.round((np.array(p)-[72,50])*[26,-30],6).tolist()

def stations(p,step=.12):
    q=np.array(p)
    s=np.r_[0,np.linalg.norm(np.diff(q,axis=0),axis=1).cumsum()]
    t=np.linspace(0,s[-1],max(3,int(s[-1]/step)+1))
    return np.column_stack([np.interp(t,s,v)for v in q.T])

def dry(p):
    # Check every traversed cell, including short clips through a corner.
    q=(np.asarray(p)-origin)*8
    delta=np.diff(q,axis=0)
    cuts=[np.arange(len(q))]
    for a in (0,1):
        u=q[:,a]
        first=np.floor(np.minimum(u[:-1],u[1:])).astype(int)+1
        counts=(np.ceil(np.maximum(u[:-1],u[1:])).astype(int)-first).clip(min=0)
        ix=np.repeat(np.arange(len(counts)),counts)
        cross=first[ix]+np.arange(len(ix))-np.repeat(counts.cumsum()-counts,counts)
        cuts.append(ix+(cross-u[ix])/delta[ix,a])
    values=np.unique(np.concatenate(cuts))
    mid=(values[1:]+values[:-1])*.5
    i=mid.astype(int)
    rc=(q[i]+(mid-i)[:,None]*delta[i]).astype(int)[:,::-1]
    return not wet[tuple(rc.T)].all() or not wet[tuple(ij(p).T)].all()

def soften(p,radius):
    raw=stations(p)
    # Linear continuation at the two ends keeps port headings stable.
    n=min(len(raw)-1,int(radius*36+2))
    q=np.pad(raw,((n,n),(0,0)),mode='reflect',reflect_type='odd')
    for r in [radius,radius*.75,radius*.5,radius*.3,.55,.26,.12,0]:
        smooth=nd.gaussian_filter1d(q,r/.12,axis=0)[n:-n] if r else np.array(p)
        smooth[0],smooth[-1]=p[0],p[-1]
        t=np.round(LineString(smooth).simplify(.008 if r else .00001).coords,6).tolist()
        t[0],t[-1]=p[0],p[-1]
        if not dry(t) and LineString(t).is_simple:return t
    raise ValueError(('unsafe arc',xy([p[0],p[-1]])))

def steer(p,coast):
    # Keep a modest offing from capes, don't chase each bay or tiny island.
    rc=ij(p)
    lo=np.maximum(rc.min(0)-110,0)
    hi=np.minimum(rc.max(0)+111,[H,W])
    water=wet[tuple(map(slice,lo,hi))]
    off=cv2.distanceTransform(water.astype('u1'),cv2.DIST_L2,5)/8
    ref=np.ones_like(water,'u1')
    cv2.polylines(ref,[(rc-lo)[:,::-1].astype('i4')],False,0,1)
    drift=cv2.distanceTransform(ref,cv2.DIST_L2,5)/8
    cost=1+1.3/(.12+off)**2+.018*drift**2
    if coast:cost+=.035*(off-4.5).clip(min=0)**2
    cost[~water]=np.inf
    path,score=route_through_array(cost,rc[0]-lo,rc[-1]-lo,fully_connected=False)
    assert np.isfinite(score)
    return [p[0]]+pt(np.asarray(path)+lo)+[p[-1]]

def arc(p,radius,coast=False):
    if coast or dry(p):
        p=steer(p,coast)
    return soften(p,radius)

"""Landward terminals and corridor routing in the new national water grid."""
from channels import *

def bank(p,dock):
    # The proposed bank must be reachable from the old bank on its own
    # land component. This prevents snapping across a narrow arm.
    start=ij(p)
    i,j=start
    if not cells(wet,p):
        if not cells(wet,dock):return p
        if wet[i-1:i+2,j-1:j+2].any() and np.count_nonzero(np.diff(cells(wet,sample([p,dock])).astype(bool)))==1:return p
    for margin in (96,224):
        lo,box=window(np.array([start]),margin)
        land=wet[box]==0
        old=oldwet[box]==0
        nearest=nd.maximum_filter(~land,3)
        candidates=np.argwhere(land&nearest)
        groups,_=nd.label(old)
        if old[tuple(start-lo)]:
            candidates=candidates[groups[tuple(candidates.T)]==groups[tuple(start-lo)]]
        if not len(candidates):continue
        score=np.linalg.norm(candidates+lo-start,axis=1)+.35*np.linalg.norm(candidates+lo-ij(dock),axis=1)
        for i in np.argsort(score)[:250]:
            q=pt(candidates[i]+lo)
            if not cells(wet,dock):return q
            if np.sum(np.diff(cells(wet,sample([q,dock])).astype(bool)))==1:return q
    # A backwater can require a bent approach along the water.
    if len(candidates):return pt(candidates[score.argmin()]+lo)
    raise ValueError(('bank',p,dock))

def costpath(p,q,ref,mode,pad=42):
    if p==q:return [p,q]
    a,b=ij([p,q])
    lo,box=window(np.array([a,b]),pad)
    water=wet[box].astype(bool)
    s=grade[box].astype(float)/100
    if mode=='boat':
        cost=np.where(water,1.,np.inf)
        cost[tuple(a-lo)]=cost[tuple(b-lo)]=1
    else:
        cost=1+1.8*s+2*s*s
        cost+=.9*nd.maximum_filter(water,9)
        if ref:
            mask=np.ones_like(water,'u1')
            cv2.polylines(mask,[(ij(ref)-lo)[:,::-1].astype('i4')],False,0,1)
            cost+=np.minimum(6,cv2.distanceTransform(mask,cv2.DIST_L2,5)*.09)
        cost[water]=np.inf if mode in ('land','dry') else 25.
    try:
        path,score=route_through_array(cost,a-lo,b-lo,fully_connected=mode not in ('boat','dry'))
        if not np.isfinite(score):return None
    except ValueError:return None
    raw=np.asarray(pt(np.array(path)+lo))
    if len(raw)<3:return [p,q]
    raw[0],raw[-1]=p,q
    clean=nd.gaussian_filter1d(raw,2.2,axis=0,mode='nearest')
    guard=nd.maximum_filter1d(cells(wet,raw),7)>0
    if mode!='boat':clean[guard|(cells(wet,clean)>0)]=raw[guard|(cells(wet,clean)>0)]
    clean[0],clean[-1]=p,q
    v=np.round(LineString(clean).simplify(.025).coords,6).tolist()
    v[0],v[-1]=p,q
    if mode=='dry':return [list(q) for q in LineString(raw).simplify(.001).coords]
    return v

def watertrack(p,q):
    if not cells(wet,q):return [p,q] # future canal
    direct=cells(wet,sample([p,q])).astype(bool)
    if np.count_nonzero(np.diff(direct))==1:return [p,q]
    return costpath(p,q,[],'boat') or [p,q]

def samebank(city,dock,current):
    # Prefer a nearby shoreline connected to the seat without a ferry.
    if not cells(wet,dock):return current
    a,b,c=ij([city,dock,current])
    lo,box=window(np.array([a,b,c]),105)
    land=wet[box]==0
    components,_=nd.label(land)
    group=components[tuple(a-lo)]
    if components[tuple(c-lo)]==group:return current
    candidates=np.argwhere((components==group)&nd.maximum_filter(~land,3))+lo
    dist=np.linalg.norm(candidates-b,axis=1)
    for i in np.argsort(dist+.25*np.linalg.norm(candidates-a,axis=1))[:60]:
        if dist[i]>max(84,1.5*np.linalg.norm(c-b)):continue
        p=pt(candidates[i])
        if np.count_nonzero(np.diff(cells(wet,sample([p,dock])).astype(bool)))==1:return p
    return current

def ports():
    for k,v in d['ports'].items():
        roads=[r for r in d['roads'] if r['dst']==k]
        old=roads[0]['pier'][0]
        dock=v['position']
        q=bank(old,dock)
        if len(roads)==1 and 'river' in v['modes']:q=samebank(roads[0]['p'][0],dock,q)
        v.update(bank=q,priorBank=old)
        for r in roads:
            r['pier']=watertrack(q,dock)
        if not cells(wet,dock) and not v.get('dates'):print('dry dock',k)
    print('ports moved',sum(v['bank']!=v['priorBank'] for v in d['ports'].values()))

def ferry(f):
    a,b=f['ends']
    ref=f.get('track',[a,b])
    mid=LineString(ref).interpolate(.5,normalized=True).coords[0]
    if not cells(wet,[a,b]).any():return ref
    try:g=[bank(p,mid) if cells(wet,p) else p for p in [a,b]]
    except ValueError:return None
    if g[0]==g[1]:return None
    v=[g[0],g[1]]
    if np.count_nonzero(np.diff(cells(wet,sample(v)).astype(bool)))!=2:
        v=costpath(*g,ref,'boat')
    if not v or not cells(wet,sample(v)).any():return None
    return v

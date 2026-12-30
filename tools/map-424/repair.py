"""Remove grazing contacts with grid cells, then share the same opposite landings."""
from roads import *

def trim(r):
    p=r['p']
    line=LineString(p)
    spans=list(runs(p))
    out=[]
    last=0
    for i,(a,b) in enumerate(spans):
        if b-a>=.55:continue
        x=max(last,a-.7,(spans[i-1][1]+a)/2 if i else 0)
        y=min(line.length,b+.7,(spans[i+1][0]+b)/2 if i+1<len(spans) else line.length)
        start,end=[list(line.interpolate(v).coords[0]) for v in [x,y]]
        path=costpath(start,end,[],'dry',14)
        if path and LineString(path).length<y-x+1.5 and not list(runs(path)):
            out.extend(substring(line,last,x).coords[:-1])
            out.extend(path[:-1])
            last=y
    if out:
        out.extend(substring(line,last,line.length).coords)
        r['p']=simple([list(q) for q in out])
        r['method']='4.24'
        profile(r)

def share():
    seen=[]
    shared=0
    # Give preference to original, well-used crossings.
    for r in sorted(d['roads'],key=lambda r:-sum(len(d['fords'][c['ford']]['members']) for c in r['cross'] if 'ford'in c)):
        line=LineString(r['p'])
        spans=list(runs(r['p']))
        edits=[]
        for i,(a,b) in enumerate(spans):
            if b-a<.55:continue
            path=substring(line,a,b)
            ends=np.array([path.coords[0],path.coords[-1]])
            candidates=[]
            for pair,track in seen:
                if abs(ends[0,0]-pair[0,0])>20:continue
                for v,t in [(pair,track),(pair[::-1],track[::-1])]:
                    delta=np.linalg.norm(ends-v,axis=1).max()
                    if delta<=1.25 and np.dot(ends[1]-ends[0],v[1]-v[0])>0:candidates.append((delta,t))
            for delta,track in sorted(candidates,key=lambda t:t[0]):
                if delta<1e-6:break
                x=max(0,a-1.6,(spans[i-1][1]+a)/2 if i else 0)
                y=min(line.length,b+1.6,(spans[i+1][0]+b)/2 if i+1<len(spans) else line.length)
                joins=[]
                for loc,tip in [(x,track[0]),(y,track[-1])]:
                    q=list(line.interpolate(loc).coords[0])
                    approach=[q,tip]
                    if list(runs(approach)):approach=costpath(q,tip,[],'dry',16)
                    if not approach or LineString(approach).length>3.6 or list(runs(approach)):break
                    joins.append(approach)
                if len(joins)!=2:continue
                edits.append((x,y,joins[0][:-1]+track+joins[1][-2::-1]))
                break
            else:seen.append((ends,[list(p) for p in path.coords]))
        if edits:
            out=[]
            last=0
            for x,y,part in edits:
                out.extend(substring(line,last,x).coords[:-1])
                out.extend(part[:-1])
                last=y
            out.extend(substring(line,last,line.length).coords)
            if LineString(out).is_simple:
                r.update(p=[list(p) for p in out],method='4.24')
                profile(r)
                shared+=len(edits)
    print('common approaches',shared)

def smooth_legs(r):
    # Only smooth the dry spans. Keep the final landing and the water
    # track fixed and reject any rounding that would clip a new cell.
    if r['method']!='4.24':return
    p=r['p']
    line=LineString(p)
    current=0
    out=[]
    for low,high in [*runs(p),(line.length,line.length)]:
        leg=substring(line,current,low)
        dry=[list(t)for t in leg.coords]
        if leg.length>.25 and len(dry)>2:
            pts=sample(dry)[::3]
            pts=np.vstack([pts,dry[-1]])
            for sigma in (5.,2.,1.):
                smooth=nd.gaussian_filter1d(pts,sigma,axis=0,mode='nearest')
                smooth[0],smooth[-1]=dry[0],dry[-1]
                test=[list(q)for q in LineString(smooth).simplify(.012).coords]
                if not wet[intervals(test)[2]].any():
                    dry=test
                    break
        out.extend(dry[:-1])
        out.extend([list(t) for t in substring(line,low,high).coords[:-1]])
        current=high
    out.append(p[-1])
    if len(out)>1 and LineString(out).is_simple:
        r['p']=out
        profile(r)

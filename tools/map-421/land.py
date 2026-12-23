"""Solve each distinct opening/endpoint pair once. Reuse cost corridors, not city positions."""
from common import *
from collections import defaultdict
import cv2,csv,sys
from scipy import ndimage as nd
from shapely.geometry import LineString
from skimage.graph import route_through_array
cv2.setNumThreads(1)
d=read(B/'graph.json')
def raster(name,code='u1'):
    return np.memmap(B/(name+'.raw'),code,'r',shape=(H,W))
wet=raster('shore')
z=raster('height','<i2')
grade=raster('slope','<u2')
form=raster('form')
gaz={r[0]:r for r in list(csv.reader(open('docs/verification/map-317/places.tsv'),delimiter='\t'))[1:]}
studies={s['registry']:s for s in a['studies'] if 'registry' in s}
trunks={r['id']:r for r in a['trunks']}
towns={}
epochs=reg['epochs']
for e in epochs:
    for k,c in e['active'].items():
        g=gaz[k]
        r=reg['cities'][k]
        if k in ('hanzhong','xicheng'):
            s=next(s for s in studies.values() if s['id']==k)
            c['xy']=s['new']['road'][0]
            c['ref']=[s['title'],*xy(c['xy'])]
        loc=tuple(ij(c['xy']))
        assert not wet[loc],(k,loc)
        c['tile']=region(c['xy'])
        c['height']=int(z[loc])
        c['seat']=c['ref'][0] if c['ref'] else g[2]
        c['ref']=c['ref'][1:3] if c['ref'] else r['base']
        h=r.get('history') or {}
        towns[k]=dict(name=r['name'],traditional=g[1],place=g[3],status=g[4],base=r['base'],old=a['towns'][k]['xy'],
                      note=h.get('detail',''),sources=[x for x in h.get('sources',[]) if isinstance(x,str)][:6])
tiles={k:dict(bounds=b,towns=sorted({i for e in epochs for i,c in e['active'].items() if c['tile']==k})) for k,b in grid()}
print('tiles',[(k,len(v['towns'])) for k,v in tiles.items() if v['towns']])
# Curves planned in a single national grid, never clipped to the source tile.
corridors=np.zeros((H,W),'u1')
def mark(p,val=1):
    cv2.polylines(corridors,[ij(p)[:,::-1].copy().astype('i4')],False,val,3)
for r in trunks.values():mark(r['points'])
for s in a['studies']:
    for l in s.get('links',[]):mark(l['points'])
for v in a['reviews']:mark(v['points'],2)
for s in studies.values():mark(s['new']['road'])
def solve(p,q):
    start,end=ij([p,q])
    dist=np.linalg.norm(end-start)
    pad=min(240,round(28+dist*.22))
    lo=np.maximum(np.minimum(start,end)-pad,0)
    hi=np.minimum(np.maximum(start,end)+pad,[H,W])
    box=tuple(map(slice,lo,hi))
    water=wet[box].astype(bool)
    s=grade[box].astype('f4')/100
    reuse=corridors[box]
    cost=1+1.8*s+3*s*s+.6*(form[box]==5)
    cost+=.38*nd.maximum_filter(water,5)
    cost[water]=10+np.minimum(45,nd.distance_transform_edt(water)[water]*2)
    cost[reuse>0]*=.60
    cost[(reuse>0)&water]*=.25
    cost[reuse==2]*=.55
    path,_=route_through_array(cost,start-lo,end-lo)
    raw=pt(np.asarray(path)+lo)
    if len(path)<4:return [p,q]
    raw=np.array(raw)
    raw[0],raw[-1]=p,q
    clean=nd.gaussian_filter1d(raw,2.6,axis=0,mode='nearest')
    # Pin wet cells, shoreline entries and exits. No smoothing across a bend.
    lock=nd.maximum_filter1d(wet[tuple(ij(raw).T)],7)>0
    lock|=wet[tuple(ij(clean).T)]>0
    clean[lock]=raw[lock]
    clean[0],clean[-1]=p,q
    result=cv2.approxPolyDP(clean.astype('f4'),.024,False).reshape(-1,2).round(5).astype(float).round(5).tolist()
    result[0],result[-1]=p,q
    return result
def landing(port,p):
    q=port['position']
    ref=studies.get(port['key'])
    if ref:return ref['new']['pier']
    if not wet[tuple(ij(q))]:
        # Engineered canal basin; offset one bank perpendicular to its course.
        line=a['later'][port['dates'][0]]
        v=np.diff(np.array(line[:2] if line[0]==q else line[-2:]),axis=0)[0]
        normal=np.array([v[1],-v[0]])/np.linalg.norm(v)
        for offset in [.38,.65,1]:
            options=[(q+sign*normal*offset).round(5).tolist() for sign in (1,-1)]
            dry=[t for t in options if not wet[tuple(ij(t))]]
            if dry:return [min(dry,key=lambda t:np.linalg.norm(np.subtract(t,p))),q]
        raise ValueError(q)
    start=ij(q)
    for margin in (36,120,280):
        lo=start-margin
        box=tuple(map(slice,lo,start+margin))
        water=wet[box]
        cells=np.argwhere((water==0)&(nd.maximum_filter(water,3)>0))+lo
        if len(cells)==0:continue
        distance=np.linalg.norm(cells-start,axis=1)
        score=distance+.64*np.linalg.norm(cells-ij(p),axis=1)+grade[tuple(cells.T)]*.02
        for cell in cells[np.argsort(score)[:100]]:
            tests=np.linspace(start+.5,cell+.5,round(2*np.linalg.norm(cell-start))+2).astype(int)
            if wet[tuple(tests[:-2].T)].all():return [pt(cell),q]
    raise ValueError(port)
def sample(p):
    line=np.array(p)
    delta=np.diff(line,axis=0)
    dist=np.r_[0,np.cumsum(np.linalg.norm(delta,axis=1))]
    t=np.linspace(0,dist[-1],max(2,int(dist[-1]*32)+2))
    return np.column_stack([np.interp(t,dist,v) for v in line.T])
future={k:LineString(p) for k,p in a['later'].items()}
for join in d['joins']:
    if join['proposed']:
        key=join['event']
        future[key]=future[key].union(LineString(join['p']))
def measure(row):
    p=row['p']
    pts=sample(p)
    ids=tuple(ij(pts).T)
    lat=np.radians(50-pts[:-1,1]/30)
    delta=np.diff(pts,axis=0)
    km=np.hypot(delta[:,0]*4.28*np.cos(lat),delta[:,1]*3.7)
    elev=z[ids]
    row.update(km=round(float(km.sum()),1),mean=round(float(grade[ids].mean()/10),1),
               peak=int(elev.max()),profile=elev[np.linspace(0,len(elev)-1,72).astype(int)].tolist())
    row['cross']=[]
    runs=np.diff(np.r_[0,wet[ids],0].astype(int))
    for i,j in zip(np.flatnonzero(runs==1),np.flatnonzero(runs==-1)):
        if j-i<2:continue
        start,end=max(0,i-1),min(j,len(pts)-1)
        row['cross'].append(dict(p=pts[[start,end]].round(6).tolist(),kind='津渡候选' if j-i>=18 else '过水待核'))
    line=LineString(p)
    for k,f in future.items():
        if not line.intersects(f):continue
        x=line.intersection(f)
        for t in getattr(x,'geoms',[x]):
            row['cross'].append(dict(p=[list(t.coords[0])],kind='开渠后复核',event=k))
    if row['method']=='4.19':
        for cross in row['cross']:
            for rev in a['reviews']:
                if 'event' not in cross and any(m['road']==row['id'] for m in rev['members']) and LineString(rev['points']).distance(LineString(cross['p']))<.3:
                    cross.update(review=rev['id'],kind=rev['status'])
                    break
    # A crest on the road is only a pass candidate, not a named historical pass.
    if elev.max()-elev.min()>140:
        peak=int(elev.argmax())
        if 0.08*len(elev)<peak<.92*len(elev):row['pass']=pts[peak].round(5).tolist()
jobs={}
legs={}
for e in epochs:
    e['roads']=[]
    active=e['active']
    e['routes']={}
    pairs={}
    for k,r in reg['roads'].items():
        if r['mode']!='land':continue
        chain=[t for t in [r['from'],*r['via'],r['to']] if t in active]
        if len(chain)<2:continue
        e['routes'][k]=chain
        for left,right in zip(chain,chain[1:]):
            src,dst=sorted([left,right])
            name=src+':'+dst+':land'
            if dst+':'+src+':land' in reg['roads']:
                src,dst=dst,src
                name=src+':'+dst+':land'
            legs[name]=(src,dst)
            pairs[name]=(tuple(active[src]['xy']),tuple(active[dst]['xy']))
    for name,(p,q) in pairs.items():
        jobs.setdefault((name,p,q),[]).append(e)
    for k,v in d['ports'].items():
        if v['id'] in active:
            p=active[v['id']]['xy']
            jobs.setdefault((k,tuple(p),None),[]).append(e)
roads=[]
for (k,p,q),dates in sorted(jobs.items(),key=lambda t:(t[0][2] is None,-len(t[1]),t[0][0])):
    p=list(p)
    row=dict(id=k,method='DEM')
    if q is not None:
        q=list(q)
        src,dst=legs[k]
        row.update(src=src,dst=dst)
        if k in trunks and p==trunks[k]['points'][0] and q==trunks[k]['points'][-1]:
            row.update(p=trunks[k]['points'],method='4.19')
    else:
        port=d['ports'][k]
        pier=landing(port,p)
        row.update(src=port['id'],dst=k,pier=pier)
        q=pier[0]
        if k in studies and studies[k]['new']['road'][0]==p:
            row.update(p=studies[k]['new']['road'],method='4.15–20')
    if 'p' not in row:
        row['p']=solve(p,q)
        mark(row['p'])
    assert row['p'][0]==p and row['p'][-1]==q,k
    measure(row)
    for e in dates:e['roads'].append(len(roads))
    roads.append(row)
    if len(roads)%100==0:print('solved',len(roads),flush=True)
print('variants',len(roads),'crossings',sum(len(r['cross']) for r in roads))
save(B/'land.json',dict(epochs=epochs,roads=roads,towns=towns,tiles=tiles))

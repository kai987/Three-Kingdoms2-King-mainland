"""Dated, offline road corridors. No changes to the campaign graph."""
from collections import defaultdict
from pathlib import Path
import gzip
import json
import sys

import cv2
import numpy as np
import rasterio
from rasterio.transform import from_origin
from scipy import ndimage as nd
from skimage.graph import route_through_array

sys.path.insert(0,'tools/map-410')
from terrain import NOTICE

build = Path('build/m413')
out = build/'public'
out.mkdir(exist_ok=True,parents=True)
campaign = json.loads(Path('game/data/campaigns/208-10.json').read_text())
positions = json.loads(Path('docs/verification/map-401/after.json').read_text())['regular']['points']
sheet = json.loads(Path('build/m410/public/network.json').read_text())
ids = ['hanzhong','jiameng','zitong','baxi','wudu','xicheng']
names = {t['id']:t['name'] for t in campaign['cities']}
names['baxi'] = '阆中'
origins = {'han':np.array([832,450]),'d22':np.array([1092,300])}
def geo(p):
    return np.round(np.asarray(p)/[26,-30]+[72,50],7).tolist()

def terrain(key):
    if key=='han':
        wet = np.fromfile(build/'han.raw','u1').reshape(960,1248)
        raw = np.empty((4800,7200),'f4')
        for i in range(4):
            for j in range(6):
                path = build/'raw'/f'Copernicus_DSM_COG_30_N{34-i}_00_E{104+j}_00_DEM.tif'
                with rasterio.open(path) as src:
                    assert src.crs.to_epsg()==4326 and src.shape==(1200,1200)
                    expect=from_origin(104+j-.5/1200,35-i+.5/1200,1/1200,1/1200)
                    assert src.transform.almost_equals(expect,precision=1e-10)
                    a=src.read(1,masked=True)
                    assert not np.ma.is_masked(a) and np.isfinite(a).all()
                    raw[i*1200:(i+1)*1200,j*1200:(j+1)*1200]=a
        # Translate point posts to cell centres before area aggregation.
        raw[:-1]=(raw[:-1]+raw[1:])*.5
        raw[:,:-1]=(raw[:,:-1]+raw[:,1:])*.5
    else:
        wet = np.fromfile('build/m412/wet.raw','u1').reshape(1200,1248)
        with rasterio.open('build/m410/public/d22-terrain.tif') as src:
            raw=src.read(1)
    z=cv2.resize(raw,(1248,len(wet)),interpolation=cv2.INTER_AREA)
    # Approximate local ellipsoidal spacings of one EQC grid cell in metres.
    lat=np.deg2rad(50-(origins[key][1]+(np.arange(len(wet))+.5)/8)[:,None]/30)
    w=np.sqrt(1-.00669438*np.sin(lat)**2)
    dx=6378137*np.pi*np.cos(lat)/(180*208*w)
    dy=6378137*np.pi*.99330562/(180*240*w**3)
    gy,gx=np.gradient(nd.gaussian_filter(z,.85))
    slope=np.rad2deg(np.arctan(np.hypot(gx/dx,gy/dy)))
    # Retain source hill detail for shaded relief.
    gy,gx=np.gradient(z)
    u,v=gx/dx*3,gy/dy*3
    shade=np.clip(128+145*((.72+.52*u+.48*v)/np.sqrt(1+u*u+v*v)-.72),22,186)
    fields=[np.rint(z).astype('<i2'),np.rint(slope*10).astype('<u2'),shade.astype('u1'),wet]
    (out/(key+'.bin')).write_bytes(gzip.compress(b''.join(a.tobytes() for a in fields),mtime=0))
    return z,slope,wet,np.column_stack([dx,dy])

def trace(cost,used,source,target,pins):
    a,b=np.array(source),np.array(target)
    # Expand the search if a route hits the artificial window edge.
    pad=78
    while True:
        lo=np.maximum(0,np.minimum(a,b)-pad)
        hi=np.minimum(cost.shape,np.maximum(a,b)+pad+1)
        sl=np.s_[lo[0]:hi[0],lo[1]:hi[1]]
        field=cost[sl]*np.where(used[sl],.76,1.)
        # Do not turn a direct strategic road into a mandatory intermediate
        # city stop. Limit excessive detours without requiring a straight line.
        yy,xx=np.ogrid[lo[0]:hi[0],lo[1]:hi[1]]
        excess=(np.hypot(yy-a[0],xx-a[1])+np.hypot(yy-b[0],xx-b[1]))/np.linalg.norm(b-a)-1
        field*=1+6*excess**2
        for i,j in pins:
            if (i,j) in (source,target): continue
            u,v=i-lo[0],j-lo[1]
            if -12<=u<field.shape[0]+12 and -12<=v<field.shape[1]+12:
                r,c=max(0,u-12),max(0,v-12)
                patch=field[r:u+13,c:v+13]
                dy,dx=np.ogrid[:patch.shape[0],:patch.shape[1]]
                patch[np.hypot(dy+r-u,dx+c-v)<10]=np.inf
        try:
            r,_=route_through_array(field,a-lo,b-lo)
        except ValueError:
            if np.all(lo==0) and np.all(hi==cost.shape):
                raise
            pad*=2
            continue
        r=np.array(r)+lo
        if not np.any(((r.min(0)<=lo+1)&(lo>0))|((r.max(0)>=hi-2)&(hi<cost.shape))):
            used[tuple(r.T)]=True
            return list(map(tuple,r.tolist()))
        pad*=2

def smooth(path,vertices,anchors,wet,bank):
    # Partition at graph junctions. Both directions use identical arcs.
    indices=[i for i,p in enumerate(path) if p in vertices]
    result=[]
    for start,end in zip(indices,indices[1:]):
        part=path[start:end+1]
        xy=np.array(part,dtype=float)[:,::-1]+.5
        xy[0]=anchors.get(part[0],xy[0])
        xy[-1]=anchors.get(part[-1],xy[-1])
        if len(xy)>3:
            inside=wet[tuple(np.asarray(part).T)]>0
            # Preserve the discrete shoreline entry and exit, including dry
            # corners where smoothing would introduce a new crossing.
            proposal=nd.gaussian_filter1d(xy,min(3.8,len(xy)/6),axis=0,mode='nearest')
            proposal[[0,-1]]=xy[[0,-1]]
            changed=wet[tuple(proposal.astype(int)[:,::-1].T)]!=inside
            # Ease bends only as far as the bank allows. Never relocate a
            # dry road across the source of a tributary during smoothing.
            safe=np.minimum(1.6,bank[tuple(np.asarray(part).T)])
            for _ in range(6):
                gap=nd.map_coordinates(bank,(proposal[:,::-1]-.5).T,order=1)
                conflict=(gap<safe-.01)&~inside
                if not conflict.any():break
                band=nd.maximum_filter1d(conflict,size=5)
                proposal[band]=(proposal[band]+xy[band])*.5
            xy[~changed]=proposal[~changed]
        result.extend(xy[:-1])
    return np.round(np.vstack([result,xy[-1]]),4)

def profile(line,z,slope,spacing):
    # Length-weighted terrain exposure, independent of vertex density.
    indices=np.floor((line[1:]+line[:-1])*.5).astype(int)
    x,y=indices.T
    dist=np.linalg.norm(np.diff(line,axis=0)*spacing[y],axis=1)
    d=np.r_[0.,dist.cumsum()]
    heights=z[tuple(line.astype(int)[:,::-1].T)]
    return dict(km=round(d[-1]/1000,1),mean=round(np.average(slope[y,x],weights=dist),2),
                steep=round(dist[slope[y,x]>=10].sum()/1000,1),
                profile=np.interp(np.linspace(0,d[-1],120),d,heights).round().astype(int).tolist())

def spans(line,wet):
    # Cut at exact cell boundaries, including diagonal corner contacts.
    state=None
    for a,b in zip(line,line[1:]):
        cuts=[0.,1.]
        for p,q in zip(a,b):
            if q!=p:
                cuts.extend((j-p)/(q-p) for j in range(int(min(p,q))+1,int(max(p,q))+1) if j<max(p,q))
        steps=sorted(set(cuts))
        for s,t in zip(steps,steps[1:]):
            if t-s<1e-9:continue
            x,y=(a+(b-a)*(s+t)/2).astype(int)
            if wet[y,x]:
                if state is None:state=[a+(b-a)*s]
                state.append(a+(b-a)*t)
            elif state is not None:
                yield np.array(state)
                state=None
    assert state is None

def plan(key):
    origin=origins[key]
    cities=ids if key=='han' else [t['id'] for t in sheet['towns']]
    towns={}
    for cid,loc,tier in positions:
        if cid in cities:
            x,y,u,v=map(float,loc.split())
            towns[cid]=dict(id=cid,name=names[cid],xy=[x,y],display=[u,v])
    rows=[r for r in campaign['travel_routes'] if r['mode']=='land' and {r['from'],r['to']}<=towns.keys()]
    z,slope,wet,spacing=terrain(key)
    print(key,'grid',wet.shape,'towns',len(towns),'routes',len(rows),flush=True)
    # Penalise steep or exposed ridges and wet, unprotected banks. The
    # historic water grid is independent of the modern surface elevation.
    relief=z-nd.gaussian_filter(z,5)
    bank=nd.distance_transform_edt(1-wet)
    depth=nd.distance_transform_edt(wet)
    cost=1+.105*slope+.013*slope**2+np.clip(relief/48,0,5)+1.6*np.exp(-bank/3)
    cost[bank<=1.5]+=7
    cost[wet>0]=4.2+.17*depth[wet>0]
    cost[depth>23]=np.inf
    holds={}
    if key=='d22':
        sea=np.fromfile('build/m412/sea.raw','u1').reshape(wet.shape)
        cost[sea>0]=np.inf
        data=json.loads(Path('game/map-d22-412-data.js').read_text().split('=',1)[1].strip().rstrip(';'))
        holds=data['ferries']
        for pair in holds.values():
            cells=((np.linspace(*pair,100)-origin)*8).astype(int)
            cost[tuple(cells[:,::-1].T)]=1.7
    anchors={};pins={}
    for k,t in towns.items():
        pt=(np.array(t['xy'])-origin)*8
        p=tuple(pt.astype(int)[::-1])
        assert not wet[p] and np.isfinite(cost[p]), k
        pins[k]=p;anchors[p]=pt
    used=np.zeros_like(wet,bool)
    edges=defaultdict(set)
    strings={}
    def length(r):
        return np.linalg.norm(np.subtract(pins[r['from']],pins[r['to']]))
    for r in sorted(rows,key=length):
        path=trace(cost,used,pins[r['from']],pins[r['to']],anchors)
        strings[r['id']]=path
        for a,b in zip(path,path[1:]):
            edges[a].add(b);edges[b].add(a)
    vertices={p for p in edges if len(edges[p])!=2}|set(anchors)
    routes=[]
    features=[]
    def eq(a):return np.round(origin+a/8,6).tolist()
    def feature(kind,points,**fields):
        features.append(dict(type='Feature',properties={'kind':kind,**fields},
            geometry=dict(type='Point' if np.ndim(points)==1 else 'LineString',coordinates=geo(points))))
    for t in towns.values():feature('city',t['xy'],id=t['id'],name=t['name'])
    for r in rows:
        line=smooth(strings[r['id']],vertices,anchors,wet,bank)
        direct=np.linspace(line[0],line[-1],int(length(r)*2)+1)
        route={k:r[k] for k in ['id','from','to']}
        route.update(profile(line,z,slope,spacing),direct=profile(direct,z,slope,spacing),points=eq(line))
        route['crossings']=[]
        feature('road',route['points'],**{k:route[k] for k in ['id','from','to','km','mean','steep']})
        for piece in spans(line,wet):
            crossing=eq(piece)
            assert key!='d22' or not sea[tuple(((piece[1:]+piece[:-1])*.5).astype(int)[:,::-1].T)].any()
            mid=np.mean(crossing,axis=0)
            match=next((n for n,x in holds.items() if np.linalg.norm(mid-np.mean(x,axis=0))<1.2),None)
            kind='ferry' if match or np.linalg.norm(piece[0]-piece[-1])>=23 else 'bridge'
            route['crossings'].append(dict(kind=kind,points=crossing,site=match))
            feature(kind,crossing,road=r['id'],site=match)
        routes.append(route)
        print(r['id'],route['km'],route['mean'],route['direct']['mean'],len(route['crossings']),flush=True)
    record=dict(key=key,origin=origin.tolist(),width=1248,height=len(wet),towns=towns,routes=routes,
                ports=[],holds=holds,notice=NOTICE)
    if key=='d22':
        for p in sheet['ports']:
            line=next(iter(data['roads'][p['id']].values()))
            record['ports'].append(dict(id=p['id'],name=p['name'],path=line))
            feature('port',line[-1],id=p['id'],name=p['name'])
        for name,pair in holds.items():feature('historical_ferry',pair,id=name)
    def save(ext,obj):
        (out/(key+ext)).write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')))
    save('.json',record)
    save('.geojson',dict(type='FeatureCollection',features=features))
if __name__=='__main__':
    for region in (sys.argv[1:] or ['han','d22']):plan(region)

"""Join both banks to connected roads in EQC space, then publish the dated overlay."""
from pathlib import Path
import json,gzip,sys
import numpy as np
from scipy import ndimage as nd
from skimage.graph import MCP_Geometric
sys.path.insert(0,'tools/map-414')
from access import spacing,profile,smooth,geo

out=Path('build/m417/public')
out.mkdir(parents=True,exist_ok=True)
d=json.loads(Path('build/m416/public/atlas.json').read_text())
raw=gzip.decompress(Path('build/m416/public/d22.bin').read_bytes())
n=1440*1248
def grid(dtype,offset):return np.frombuffer(raw,dtype,n,n*offset).reshape(-1,1248)
z=grid('<i2',0)
slope=grid('<u2',2)*.1
wet=grid('u1',6)
bank=nd.distance_transform_edt(1-wet)
metric=spacing(270,len(z))
origin=np.array([1092,270])
def pix(x):return (np.asarray(x)-origin)*8
def world(x):return np.round(x/8+origin,6).tolist()
def write(path,data):path.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
features=[]
def feature(k,pts,**fields):
    typ='Point' if np.ndim(pts)==1 else 'LineString'
    features.append(dict(type='Feature',properties=dict(kind=k,**fields),geometry=dict(type=typ,coordinates=geo(pts))))

# Prefer dry junctions clear of bridge mouths. A previously connected link can
# itself be a target, so later crossings share an approach instead of duplicating it.
goals={}
network={}
def soften(xy,road,i):
    # Smooth the octile search path across a whole bend. At the junction
    # the approaching tangent shares the nearer heading of the trunk.
    from scipy.interpolate import CubicHermiteSpline
    n=len(xy)
    tangent=road[min(len(road)-1,i+4)]-road[max(0,i-4)]
    tangent=tangent/np.linalg.norm(tangent)
    if tangent@(xy[-1]-xy[-8])<0:tangent=-tangent
    for sigma in [n*.16,n*.1,n*.055,2]:
        curve=nd.gaussian_filter1d(np.pad(xy,((n,n),(0,0)),mode='reflect',reflect_type='odd'),sigma,axis=0)[n:n*2]
        curve[[0,-1]]=xy[[0,-1]]
        for span in [min(28,n//4),min(15,n//5),6]:
            j=n-span-1
            delta=curve[-1]-curve[j]
            direction=delta/np.linalg.norm(delta)
            end=tangent+.40*direction
            end/=np.linalg.norm(end)
            fit=CubicHermiteSpline([0,span],curve[[j,-1]],[curve[j]-curve[j-1],end*np.linalg.norm(delta)/span])
            result=np.vstack([curve[:j],fit(np.arange(span+1))])
            check=(result[:-1,None]+np.diff(result,axis=0)[:,None]*np.linspace(0,1,20)[None,:,None]).reshape(-1,2)
            if np.min(nd.map_coordinates(bank,(check[:,::-1]-.5).T,order=1))>1.15:
                return result
    raise ValueError('no safe approach')

def add(key,points):
    network[key]=pix(points)
    for i,(x,y) in enumerate(network[key]):
        if not (0<=x<624 and 864<=y<1440):continue
        cell=int(y),int(x)
        if bank[cell]>=3:goals.setdefault(cell,(key,i,points[i]))
for t in d['trunks']:add(t['id'],t['points'])
sites={s['id']:s for s in d['studies']}
for s in d['studies']:
    if s.get('new') and s['old' if 'old' in s else 'new']['road'][0]==s['new']['road'][0]:
        add(s['id'],s['new']['road'])
cost=1+.13*slope+.018*slope**2+4*np.exp(-bank/4)
cost[wet>0]=np.inf
cost[bank<1.5]=np.inf
for name in ['baima','yanjin','cangting']:
    s=sites[name]
    s['links']=[]
    feature('ferry',s['ends'],id=name)
    for side,p in enumerate(s['ends']):
        key=name+'-'+str(side)
        start=tuple(pix(p).astype(int)[::-1])
        # All existing connected road vertices compete on the same cost surface.
        solver=MCP_Geometric(cost)
        dist,_=solver.find_costs([start],list(goals),find_all_ends=False)
        goal=min(goals,key=lambda cell:dist[cell])
        assert np.isfinite(dist[goal]),key
        target,i,q=goals[goal]
        path=list(map(tuple,solver.traceback(goal)))
        anchors={start:pix(p),goal:pix(q)}
        line=smooth(path,set(anchors),anchors,wet,bank)
        line=soften(line,network[target],i)
        pts=world(line)
        pts[0],pts[-1]=p,q
        summary=profile(line,z,slope,metric)
        data=dict(id=key,side=side,target=target,vertex=i,points=pts,**summary)
        s['links'].append(data)
        feature('ferry_road',pts,id=key,target=target,vertex=i,km=data['km'])
        feature('junction',q,id=key,target=target,vertex=i)
        print(key,'to',target,i,'km',data['km'],'mean',data['mean'],'end',q)
        add(key,pts)
d['oldLanes']={}
for k,pts in json.loads((out.parent/'sea.json').read_text()).items():
    d['oldLanes'][k]=d['lanes'][k]
    d['lanes'][k]=pts
    feature('old_sea',d['oldLanes'][k],id=k)
    feature('sea',pts,id=k)
d['deltaRoutes']=[i for i,v in enumerate(d['voyages']) if any(k in d['oldLanes'] for k,_ in v['parts'])]
print('rerouted',[d['voyages'][i]['id'] for i in d['deltaRoutes']])
write(out/'atlas.json',d)
write(out/'connections.geojson',dict(type='FeatureCollection',features=features))

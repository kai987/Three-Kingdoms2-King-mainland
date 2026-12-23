"""Prepare the world-pack road, ferry and ocean survey. No changes to leg costs."""
from atlas import *
from remake.world_campaign import SITES,ROUTES,GATEWAYS,SOURCES,WEST,WA,SOUTH
from skimage.graph import route_through_array
from shapely.geometry import LineString
from shapely.ops import substring
cv2.setNumThreads(1)
elev,slope,_,_,_,wet=layers()
data=read('build/m425/public/national.json')
def project(p):return [] if not p else np.round((np.asarray(p)-[72,50])*[26,-30],6).tolist()
def sheet(p):
    return next(k for k,(x,y,w,h) in sheets() if x<=p[0]<x+w and y<=p[1]<y+h)
def sample(p,step=.025):
    a=np.asarray(p)
    s=np.r_[0,np.linalg.norm(np.diff(a,axis=0),axis=1).cumsum()]
    u=np.linspace(0,s[-1],int(s[-1]/step)+2)
    return np.column_stack([np.interp(u,s,v) for v in a.T])
def values(field,p):return field[tuple(coords(p).T)]
def region_box(rc,pad):
    lo=np.maximum(rc.min(axis=0)-pad,0)
    hi=np.minimum(rc.max(axis=0)+pad+1,[height,width])
    return lo,tuple(map(slice,lo,hi))
def relocate(p):
    y,x=coords(p)
    if not wet[y,x]:return p
    offset,box=region_box(np.array([[y,x]]),100)
    coast=wet[box]
    sites=np.argwhere(coast==0)
    clearance=cv2.distanceTransform((coast==0).astype('u1'),cv2.DIST_L2,5)
    cost=np.linalg.norm(sites+offset-[y,x],axis=1)-.78*np.minimum(12,clearance[tuple(sites.T)])
    return centre(sites[cost.argmin()]+offset)
def channel(points,ship):
    rc=coords(points)
    for pad in (96,320,720):
        off,box=region_box(rc,pad)
        water=wet[box]>0
        prior=np.ones_like(water,'u1')
        cv2.polylines(prior,[(rc-off)[:,::-1].astype('i4')],False,0,1)
        drift=cv2.distanceTransform(prior,cv2.DIST_L2,5)
        if ship:
            depth=cv2.distanceTransform(water.astype('u1'),cv2.DIST_L2,5)
            cost=np.where(water,1+75/(2+depth)**2+.00012*drift**2,np.inf)
        else:
            grade=slope[box].astype('f')/100
            cost=1+grade*1.9+np.minimum(8,grade**2)+np.minimum(9,drift*.014)
            cost+=.8*nd.maximum_filter(water,9)
            cost[water]=38
        try:
            path,weight=route_through_array(cost,rc[0]-off,rc[-1]-off,fully_connected=not ship)
            if np.isfinite(weight):break
        except ValueError:pass
    else:raise ValueError((points[0],points[-1]))
    raw=np.array(centre(np.array(path)+off))
    if len(raw)<3:return [points[0],points[-1]]
    for sigma in ([12,6,3,1,0] if ship else [5]):
        q=nd.gaussian_filter1d(raw,sigma,axis=0,mode='nearest') if sigma else raw
        if not ship:q[nd.maximum_filter1d(values(wet,raw),14)>0]=raw[nd.maximum_filter1d(values(wet,raw),14)>0]
        q[0],q[-1]=points[0],points[-1]
        p=np.round(LineString(q).simplify(.02 if sigma else .00001).coords,6).tolist()
        if not ship or values(wet,sample(p,.004)).all():return p
    raise ValueError(points[0])
def water_spans(path):
    # Include every actual grid intersection, even a one-cell crossing.
    a=np.asarray(path)
    lengths=np.linalg.norm(np.diff(a,axis=0),axis=1)
    s=np.r_[0,lengths.cumsum()]
    cuts=[s]
    for v in a.T*8:
        start=np.floor(np.minimum(v[:-1],v[1:])).astype(int)+1
        count=(np.ceil(np.maximum(v[:-1],v[1:])).astype(int)-start).clip(min=0)
        i=np.repeat(np.arange(len(count)),count)
        step=start[i]+np.arange(len(i))-np.repeat(count.cumsum()-count,count)
        cuts.append(s[i]+lengths[i]*(step-v[i])/np.diff(v)[i])
    t=np.unique(np.concatenate(cuts))
    mid=(t[1:]+t[:-1])*.5
    occupied=values(wet,np.column_stack([np.interp(mid,s,v)for v in a.T]))>0
    jumps=np.diff(np.r_[0,occupied,0])
    line=LineString(path)
    for i,j in zip(np.flatnonzero(jumps==1),np.flatnonzero(jumps==-1)):
        if t[j]-t[i]<1e-7:continue
        part=substring(line,max(mid[i-1],t[i]-.02),min(mid[j],t[j]+.02))
        ends=[list(part.coords[0]),list(part.coords[-1])]
        assert not values(wet,ends).any()
        yield dict(p=ends,kind='规划津渡' if part.length>=.6 else '短跨待核',track=list(part.coords))
def road(src,dst,key,points,pier=None):
    path=channel(points,False)
    # Very short quays can run diagonally through a staircase of shore
    # pixels. Push the midpoint inland if the chord touches a wet corner.
    if pier and len(path)==2 and np.linalg.norm(np.subtract(*path))<.5:
        mid=np.mean(path,axis=0)
        choices=[mid+[dx,dy]for dx in [-.0625,0,.0625]for dy in [-.0625,0,.0625]]
        for pt in sorted(choices,key=lambda t:np.linalg.norm(t-mid)):
            candidate=[path[0],pt.tolist(),path[-1]]
            if not values(wet,sample(candidate,.001)).any() and not values(wet,sample(candidate,.01)).any() and not values(wet,np.array(candidate)).any():
                if not np.array_equal(pt,mid):path=candidate
                break
    q=sample(path)
    z=values(elev,q)
    x,y=np.diff(np.asarray(path),axis=0).T
    km=float(np.hypot(x*4.28*np.cos(np.radians(50-np.array(path[:-1])[:,1]/30)),y*3.7).sum())
    row=dict(src=src,dst=dst,id=key,p=path,cross=list(water_spans(path)),profile=z[np.linspace(0,len(z)-1,72).astype(int)].tolist(),
             mean=round(float(values(slope,q).mean()/10),1),peak=int(z.max()),km=round(km,1),method='DEM',frontier=True)
    if pier:row['pier']=pier
    data['roads'].append(row)
    for e in data['epochs']:
        if src in e['active'] and (pier or dst in e['active']):
            e['roads'].append(len(data['roads'])-1)
            if not pier:e['routes'][key]=[src,dst]
    if not pier:data['catalog'][key]=dict(mode='land',history={})
def quay(city,proposal):
    # Keep distinct coasts of a peninsula. Use sea-connected cells only.
    key=city+'@'+','.join(map(str,proposal))
    if key in data['ports']:return key
    anchor=project(proposal)
    seat=where[city]
    lo,box=region_box(coords([anchor]),180)
    water=wet[box]==1
    shore=np.argwhere((~water)&nd.maximum_filter(water,3))
    score=np.linalg.norm(shore+lo-coords(anchor),axis=1)+.27*np.linalg.norm(shore+lo-coords(seat),axis=1)
    for cell in shore[np.argsort(score)]:
        ye,xe=cell+lo
        options=[[ye+i,xe+j] for i,j in [(0,1),(1,0),(0,-1),(-1,0)]if wet[ye+i,xe+j]==1 and ocean[ye+i,xe+j]]
        if not options:continue
        bank=centre([ye,xe])
        if bank==seat:continue
        dock=centre(np.array(options[0]))
        break
    else:raise ValueError(('harbour',key))
    data['ports'][key]=dict(id=city,key=key,position=dock,bank=bank,old=anchor,tile=sheet(bank),modes=['sea'],node=key,
        label=SITES[city][0]+'海港',links=[],study=None,reason='按扩展剧本线位和通海格网拟定，非确考古港。')
    road(city,key,key,[seat,bank],[bank,dock])
    return key

where={}
for k in GATEWAYS:
    positions={tuple(e['active'][k]['xy']) for e in data['epochs'] if k in e['active']}
    assert len(positions)==1
    where[k]=list(positions.pop())
for k,(name,seat,note,lon,lat,group) in SITES.items():
    p=project([lon,lat])
    q=where[k]=relocate(p)
    ref=SOURCES.get(k,WEST if group=='X' else WA if group in 'WKNP' else SOUTH)
    data['towns'][k]=dict(name=name,traditional=name,base=[lon,lat],old=p,place=seat,sources=[ref],note=note+'。沿用扩展剧本地望，岸上接道点为地形推定。')
    if q!=p:print('bank adjustment',k,p,q)
    for e in data['epochs']:
        e['active'][k]=dict(label=name,seat=seat,ref=[lon,lat],xy=q,height=int(values(elev,q)),tile=sheet(q))
print('seats',len(SITES))
_,labels=cv2.connectedComponents((wet==1).astype('u1'),connectivity=4)
ocean=labels==labels[6000,14700]
assert ocean.sum()>1e7 and wet[6000,14700]
del labels
for a,b,mode,via in ROUTES:
    if mode!='sea':
        road(a,b,a+':'+b+':land',[where[a],*project(via),where[b]])
        continue
    key=a+':'+b+':sea'
    src,dst=quay(a,via[0]),quay(b,via[-1])
    ports=[data['ports'][k] for k in [src,dst]]
    for v in ports:v['links'].append(len(data['voyages']))
    p=channel([ports[0]['position'],*project(via[1:-1]),ports[1]['position']],True)
    data['paths'][key]=dict(kind='sea',nodes=[src,dst],p=p,event=None,coastal=True)
    data['voyages'].append({'id':key,'from':a,'to':b,'parts':[[key,False]],'stops':[src,dst],'group':'sea'})
    print('sea',key,len(p))
data['tiles']={k:dict(bounds=b,towns=sorted({i for e in data['epochs'] for i,c in e['active'].items() if c['tile']==k})) for k,b in sheets()}
# The engine assembles 32 additional itineraries from the same nautical
# legs. Traverse the surveyed graph, preserving the actual terminal berths.
from remake.estuary_data import PASSAGES,CANALS
import networkx as nx
def passages():
    graph=nx.Graph()
    for key,path in data['paths'].items():
        if path['kind'] not in ('river','sea') or path.get('event'):continue
        graph.add_edge(*path['nodes'],key=key,weight=LineString(path['p']).length)
    itineraries={v['id']:v for v in data['voyages']}
    def add(row,stops):
        src,dst=[data['ports'][k]['node']for k in stops]
        chain=nx.shortest_path(graph,src,dst,weight='weight')
        parts=[]
        for a,b in zip(chain,chain[1:]):
            k=graph[a][b]['key']
            parts.append([k,data['paths'][k]['nodes'][0]!=a])
        for k in stops:data['ports'][k]['links'].append(len(data['voyages']))
        data['voyages'].append(dict(id=row['id'],stops=stops,parts=parts,group=row['mode'],**{'from':row['from'],'to':row['to']}))
    for row,refs,via in PASSAGES:
        ends=[]
        for name,k in [('from',0),('to',-1)]:
            v=itineraries[refs[k][0]]
            ends.append(next(s for s in v['stops']if data['ports'][s]['id']==row[name]))
        add(row,ends)
    hai=next(r for r,_ in CANALS if r['canal']=='hai')
    add(hai,['bohai@941,165','zhangwu@933,141'])
passages()
data['world426']=True
save(out/'world.json',data)
print('towns ports roads voyages sheets',*[len(data[k]) for k in ['towns','ports','roads','voyages','tiles']])
from national_export import export
export(data,out/'world.gpkg')

"""Assemble the hydrographic graph. The map mask is not evidence of navigability."""
from common import *
import cv2
from shapely.geometry import LineString
from shapely.ops import nearest_points
from scipy import ndimage as nd
from skimage.graph import route_through_array

cv2.setNumThreads(1)

def sample(path):
    q=np.array(path)
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))]
    return np.column_stack([np.interp(np.linspace(0,d[-1],int(d[-1]*40)+2),d,v) for v in q.T])
def dry(p):
    return int(np.sum(wet[tuple(ij(sample(p)).T)]==0))
def simplify(p):
    return cv2.approxPolyDP(np.array(p,'f4'),.001,False).reshape(-1,2).tolist()
def channel(p,q,pad=55,reference=None):
    start,end=ij([p,q])
    rc=ij(reference) if reference is not None else np.array([start,end])
    lo=rc.min(0)-pad
    hi=rc.max(0)+pad
    box=tuple(map(slice,lo,hi))
    water=wet[box]
    cost=np.where(water,1+3/(nd.distance_transform_edt(water)+.1),np.inf)
    if reference is not None:
        # Trace along the recorded bank corridor, allowing for shifted delta
        # mouths. Keep deviations for audit. Never create navigation rights.
        off=np.ones(water.shape,'u1')
        cv2.polylines(off,[(rc-lo)[:,::-1].copy().astype('i4')],False,0,1)
        cost+=nd.distance_transform_edt(off)*.35
        ids,_=nd.label(water)
        if not ids[tuple(start-lo)]:
            cells=np.argwhere(ids==ids[tuple(end-lo)])+lo
            start=cells[np.argmin(np.linalg.norm(cells-start,axis=1))]
            p=pt(start)
    # No diagonal shortcuts across dry pixels.
    path,_=route_through_array(cost,start-lo,end-lo,fully_connected=False)
    raw=np.array([p]+pt(path+lo)+[q])
    out=[p]+simplify(pt(path+lo))+[q]
    for strength in (3,2,1,.65):
        smooth=nd.gaussian_filter1d(raw,strength,axis=0,mode='nearest')
        smooth[0],smooth[-1]=p,q
        test=cv2.approxPolyDP(smooth.astype('f4'),.014,False).reshape(-1,2).astype(float).round(6).tolist()
        test[0],test[-1]=p,q
        if dry(test)==0 and dry(sample(test))==0:
            out=test
            break
    assert dry(out)==0
    return out
def stamp(target,points,r):
    cv2.polylines(target,[ij(points)[:,::-1].copy().astype('i4')],False,1,r)
wet=np.memmap(B/'wet.raw','u1','c',shape=(H,W))
z=np.memmap(B/'height.raw','<i2','r',shape=(H,W))
# Pearl estuary. Only the historical bay between the river end and the
# continuous sea is proposed. Do not fill today's whole delta.
pearl='737,796:796,824'
mouth=[[1074.062,807.188],[1075.32,807.62],[1076.59,807.84],[1077.98,808.75],
       [1078.37,809.68],[1078.9,810.9],[1078.15,814.48]]
oldwet=wet.copy()
for i in range(1,len(mouth)):
    stamp(wet,mouth[i-1:i+1],9+2*i)
wet[(wet!=oldwet)&(z>12)]=0
print('Pearl bay additional cells',int(wet.sum()-oldwet.sum()),'modern elevation median/max',np.percentile(z[wet!=oldwet],[50,100]))
# Hydro review and deployment use the same shoreline.
wet.tofile(B/'shore.raw')
oldwet=None
canals=a['canals']
voyages=a['voyages']
ports=a['ports']
studies={s['registry']:s for s in a['studies'] if 'registry' in s}
paths={}
def add(k,kind,event=None,p=None):
    if k not in paths:
        paths[k]=dict(kind=kind,event=event,p=p or a['lanes'][k])
for v in voyages:
    for k,_ in v['parts']:
        add(k,v['group'])
for k in a['xinhe']['route']:
    add(k,'river')
add('941,165:992,184','river')
for k in ['hanzhong@421,439','xicheng@475,444']:
    ports[k]['position']=studies[k]['new']['pier'][-1]
for k in ['421,439:475,444','475,444:556,453']:
    line=paths[k]
    p=line['p']
    start=ports['hanzhong@421,439']['position'] if k.startswith('421') else ports['xicheng@475,444']['position']
    end=ports['xicheng@475,444']['position'] if k.startswith('421') else p[-1]
    print('Han',k,'previous dry samples',dry(p))
    line['p']=channel(start,end,115)
    line['old']=p
add(pearl,'river',p=channel(mouth[0],ports['nanhai@796,824']['position']))
for key,c in canals.items():
    if key not in a['later']:
        v=next(v for v in voyages if v['from']+':'+v['to']==c['route'])
        c['edges']=[k for k,r in v['parts']]
        c['stops']=v['stops']
        # Preserve the western branch shared with the Yan / Zhangwu itinerary.
        if key.endswith('_quan'):
            c['edges']=c['edges'][1:]
        for k in c['edges']:
            paths[k]['event']=key
    else:
        ends=[','.join(map(str,point)) for point in (c['course'][0],c['course'][-1])]
        k=':'.join(ends)
        add(k,'canal',key,a['later'][key])
        c['edges']=[k]
        c['stops']=[id+'@'+node for id,node in zip(c['route'].split(':'),ends)]
        for stop in c['stops']:
            if stop not in ports:
                entry=next(e for e in a['extras'] if e['key']==stop)
                ports[stop]=dict(entry,links=[],modes=['canal'],dates=[])
            ports[stop]['dates'].append(key)
        voyages.append(dict(id=key,group='canal',parts=[[k,False]],stops=c['stops'],
                            **dict(zip(['from','to'],c['route'].split(':')))))
for k,v in paths.items():
    if v['kind']!='canal' or k in a['lanes']:
        assert dry(v['p'])==0,k
# Link engineering ends to nearby real water, using only wet paths. Other
# endpoints remain intermodal via their owner's road, never a straight cut.
def keys():
    d={}
    for k,v in paths.items():
        for node,p in zip(k.split(':'),(v['p'][0],v['p'][-1])):
            assert d.setdefault(node,p)==p,(node,d[node],p)
    return d
nodes=keys()
# Explore-only landings need local approaches to the regular coastal line.
# Resolve coincident keys by exact coordinates; never snap across a spit.
aliases={}
bypos={}
for j,point in nodes.items():
    aliases[j]=bypos.setdefault(tuple(point),j)
for node,join in [('1056,308','1095,329'),('400,908','451,879'),('1148,568','1155,587')]:
    key=node+':'+join
    add(key,'sea',p=channel(nodes[node],nodes[join],175))
    paths[key]['coastal']=True
    print('coastal branch',key)
base=[j for j,p in nodes.items() if ',' in j and wet[tuple(ij(p))] and any(j in k.split(':') and not v['event'] for k,v in paths.items())]
for key,port in ports.items():
    n=key.split('@')[1]
    assert nodes[n]==port['position'],(key,nodes[n],port['position'])
    if 'dates' not in port or not wet[tuple(ij(nodes[n]))]:continue
    for dest in sorted(base,key=lambda j:np.linalg.norm(np.subtract(nodes[j],nodes[n]))):
        dist=np.linalg.norm(np.subtract(nodes[n],nodes[dest]))
        if dist>22:break
        try:
            route=channel(nodes[n],nodes[dest])
        except ValueError:
            continue
        if np.linalg.norm(np.diff(route,axis=0),axis=1).sum()>dist*2+1:continue
        add(n+':'+dest,'river',p=route)
        paths[n+':'+dest]['dates']=port['dates']
        print('canal outlet',n,dest)
        break
# Intersections of an engineered reach with an existing waterway are
# proposed transfer nodes. Do not equate a line crossing to navigation rights.
joins=[]
for suffix,host in [('li','812,277:836,249'),('lukou','855,166:898,136'),
                    ('pogang','1050,401:1089,406'),('baima','831,198:879,168'),
                    ('baima','863,224:941,165'),('taolu','767,359:881,398'),
                    ('jia','767,359:881,398'),('bian','710,316:811,278'),('baichi','816,432:904,386')]:
    event='historical_canal_'+suffix
    key=canals[event]['edges'][0]
    edge=LineString(paths[key]['p'])
    trunk=LineString(paths[host]['p'])
    begin,end=nearest_points(edge,trunk)
    p,q=list(begin.coords[0]),list(end.coords[0])
    gap=begin.distance(end)
    assert gap<=6.4
    link=[p]
    if gap>.01:
        # Unverified connecting excavations are a separate assumption.
        start,finish=ij([p,q])
        lo=np.minimum(start,finish)-24
        box=tuple(map(slice,lo,np.maximum(start,finish)+24))
        h=z[box].astype(float)
        cost=np.where(wet[box],1,2+np.abs(h-h[tuple(start-lo)])**1.3)
        rc,_=route_through_array(cost,start-lo,finish-lo)
        route=nd.gaussian_filter1d(np.array(pt(rc+lo)),1.25,axis=0)
        link+=np.round(route,5).tolist()+[q]
    joins.append(dict(event=event,edge=key,host=host,p=link,proposed=gap>.01))
    print('transfer',suffix,host,round(gap,3))
registry=read('build/m416/registry.json')['ports']
for k,v in ports.items():
    v['study']=studies.get(k,{}).get('id')
    v['old']=registry.get(k,v)['position']
    v.pop('points',None)
names=read('game/config/river-network.json')
# Identify hydrological strokes by the original network keys, not by guessing
# a river from the nearest city. Preserve ambiguous and off-sheet records.
refs={}
for r in names['reaches']:
    ref=names['rivers'][r['river']]
    refs[r['id']]=r['river']
    ends=[' '.join(map(str,names['nodes'][r[side]]['position'])) for side in ('from','to')]
    refs[':'.join(ends)]=r['river']
    for e in (ends,ends[::-1]):
        k=':'.join(t.replace(' ',',') for t in e)
        if k in paths:paths[k]['river']=r['river']
names_local=read('game/config/river-bends-29.json')['tributaries']
strokes=[]
for i,r in enumerate(read(B/'hydro.json')):
    key=r['key']
    coords=np.array(r['points'])[:,:2]
    inside=(coords[:,0]>=312)&(coords[:,0]<1560)&(coords[:,1]>=0)&(coords[:,1]<1200)
    row=dict(key=key,river=refs.get(key,key.split(':')[0]),index=i,points=len(coords),inside=int(inside.sum()))
    if key in names_local:row['name']=names_local[key][0]
    if inside.any():
        subset=coords[inside]
        row['dry']=int(np.sum(~wet[tuple(ij(subset).T)].astype(bool)))
        row['p']=coords.round(4).tolist()
        if key in ['han:hanzhong:xicheng','han:xicheng:shangyong','pearl:cangwu:nanhai']:
            row['replacement']={'han:hanzhong:xicheng':'421,439:475,444','han:xicheng:shangyong':'475,444:556,453','pearl:cangwu:nanhai':pearl}[key]
    strokes.append(row)
# Retain superseded geometry separately. A dry reference line is never
# drawn as today's river. Prefer dated registered reaches at a shifted bank.
stroke_aliases={'yellow:wei-jin-mouth':'964,199:995,187','964 199:995 186':'964,199:995,187',
         'si':'945,286:966,340','yi_shu':'1001,287:1006,354','baigou':'812,277:836,249',
         'pinglu':'855,166:898,136','ziya':'863,224:941,165','daqing':'879,168:956,135'}
for r in strokes:
    if not r['dry'] and not dry(r['p']):continue
    alias=stroke_aliases.get(r['key'],r['key'].replace(' ',','))
    if alias in paths:r['replacement']=alias
    elif 'replacement' not in r:
        pts=np.asarray(r['p'])
        candidates=[(np.linalg.norm(np.subtract([v['p'][0],v['p'][-1]],pts[[0,-1]][::sign]),axis=1).max(),k)
                    for k,v in paths.items() if v['kind']=='river' for sign in [1,-1]]
        error,key=min(candidates)
        if error<12:r['replacement']=key
    if 'replacement' not in r:
        original=r['p']
        points=channel(original[0],original[-1],90,original)
        r['aligned']=points
        r['deviation']=round(float(LineString(original).hausdorff_distance(LineString(points))),2)
        print('water constrained',r['key'],r['deviation'])
print('strokes' ,len(strokes),'in grid',sum(bool(v['inside']) for v in strokes),'scattered dry samples',sum(v.get('dry',0)>0 for v in strokes))
print('ports',len(ports),'lanes',len(paths),'voyages',len(voyages))
save(B/'graph.json',dict(joins=joins,aliases=aliases,ports=ports,paths=paths,canals=canals,voyages=voyages,strokes=strokes,
                         rivers=names['rivers'],mouth=mouth))

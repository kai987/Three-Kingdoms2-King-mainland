from rebank import *
from shapely.ops import unary_union
from shapely import get_parts
import networkx as nx

def simple(p):
    line=LineString(p)
    if line.is_simple:return p
    g=nx.Graph()
    for part in get_parts(unary_union(line)):
        for a,b in zip(part.coords,part.coords[1:]):g.add_edge(a,b,weight=np.linalg.norm(np.subtract(a,b)))
    return [list(q) for q in nx.shortest_path(g,tuple(p[0]),tuple(p[-1]),weight='weight')]

def intervals(p):
    # Split each edge exactly at raster boundaries. Using one midpoint per
    # interval catches even short diagonal clips missed by regular sampling.
    q=np.asarray(p)
    steps=np.diff(q,axis=0)
    lengths=np.linalg.norm(steps,axis=1)
    start=np.r_[0,np.cumsum(lengths)]
    spans=[start]
    for axis in (0,1):
        x=q[:,axis]*8
        a=np.floor(np.minimum(x[:-1],x[1:])).astype(int)+1
        b=np.ceil(np.maximum(x[:-1],x[1:])).astype(int)
        count=(b-a).clip(min=0)
        k=np.repeat(np.arange(len(count)),count)
        t=(a[k]+np.arange(len(k))-np.repeat(count.cumsum()-count,count)-x[k])/np.diff(x)[k]
        spans.append(start[k]+t*lengths[k])
    cut=np.unique(np.concatenate(spans))
    mid=(cut[1:]+cut[:-1])/2
    rc=tuple(ij(np.column_stack([np.interp(mid,start,c)for c in q.T])).T)
    return cut,mid,rc

def runs(p):
    cut,mid,rc=intervals(p)
    occupied=wet[rc]>0
    change=np.diff(np.r_[0,occupied,0])
    assert not occupied[0] and not occupied[-1],(p[0],p[-1])
    for i,j in zip(np.flatnonzero(change==1),np.flatnonzero(change==-1)):
        if cut[j]-cut[i]<1e-7:continue
        yield max(mid[i-1],cut[i]-.025),min(mid[j],cut[j]+.025)

def route_leg(a,b,ref):
    if a==b:return [a,b]
    # Preserve intact spans and only solve again when a shoreline has moved.
    if ref and a==list(ref[0]) and b==list(ref[-1]):
        _,_,rc=intervals(ref)
        if not wet[rc].any():return [list(p) for p in ref]
    land=costpath(a,b,ref,'land')
    direct=np.linalg.norm(np.subtract(a,b))
    if land and LineString(land).length<max(2*direct,1+1.25*LineString(ref).length):return land
    return costpath(a,b,ref,'mixed')

def reroute(r,tracks):
    original=LineString(r['p'])
    a,b=r['p'][0],r['pier'][0] if 'pier' in r else r['p'][-1]
    _,_,rc=intervals(r['p'])
    if b==r['p'][-1] and not np.any(wet[rc]!=oldwet[rc]) and not any(c.get('ford') in tracks and tracks[c['ford']]!=d['fords'][c['ford']]['track'] for c in r['cross']):return
    # Around the newly drawn Hun headwater a dry approach avoids a long
    # diagonal crossing which follows the water rather than traversing it.
    if 'pier' in r or r['id']=='xuantu:guonei:land':
        dry=costpath(a,b,r['p'],'land',70)
        if dry and LineString(dry).length<=1.45*original.length+4:
            r.update(p=simple(dry),method='4.24')
            profile(r)
            return
    steps=[]
    for c in r['cross']:
        ident=c.get('ford')
        if not ident or not tracks[ident]:continue
        track=tracks[ident]
        if c['p'][0]!=d['fords'][ident]['ends'][0]:track=track[::-1]
        steps.append((*[original.project(Point(p)) for p in c['p']],track))
    if 'valley' in r:
        for name,p in r['controls']:
            loc=original.project(Point(p))
            if not cells(wet,p) and not any(lo<=loc<=hi for lo,hi,t in steps):steps.append((loc,loc,[p]))
    v=[a]
    prev=0
    for low,high,path in sorted(steps)+[(original.length,original.length,[b])]:
        ref=list(substring(original,prev,low).coords)
        if len(ref)<2:ref=[v[-1],path[0]]
        v.extend(route_leg(v[-1],path[0],ref)[1:])
        v.extend(path[1:])
        prev=high
    path=simple([q for i,q in enumerate(v) if not i or q!=v[i-1]])
    if len(path)<2:path=[a,b]
    assert path[0]==a and path[-1]==b,r['id']
    r.update(p=path,method='4.24')
    profile(r)

def crosswalk():
    old=d['fords']
    registry={}
    serial=len(old)
    future={k:LineString(p) for k,p in a['later'].items()}
    def add(n,r):
        nonlocal serial
        orig=r['cross']
        r['cross']=[]
        line=LineString(r['p'])
        for low,high in runs(r['p']):
            track=[list(p)for p in substring(line,low,high).coords]
            ends=[track[0],track[-1]]
            assert not cells(wet,ends).any(),(n,ends)
            choices=[]
            for c in orig:
                if 'event' in c:continue
                q=np.mean(c['p'],axis=0)
                dist=LineString(track).distance(Point(q))
                if dist<max(2,.75*(high-low)):choices.append((dist,c))
            src=min(choices,key=lambda x:x[0])[1] if choices else {}
            current=dict(p=ends,kind='过水待核')
            if src.get('review'):current['review']=src['review']
            if high-low>=.55 or high-low>=.25 and src.get('ford'):
                key=src.get('ford')
                # Require both bank contacts on the actual road, with no
                # shortcut between opposite banks at a meandering junction.
                candidates=[]
                for ident,f in registry.items():
                    delta=np.linalg.norm(np.subtract(f['ends'],ends),axis=1)
                    flip=np.linalg.norm(np.subtract(f['ends'][::-1],ends),axis=1)
                    if min(delta.max(),flip.max())<.15 and all(line.distance(Point(p))<1e-5 for p in f['track']):
                        candidates.append(ident)
                if candidates:
                    key=candidates[0]
                    f=registry[key]
                    current['p']=sorted(f['ends'],key=lambda p:line.project(Point(p)))
                else:
                    if key in registry or not key:
                        serial+=1
                        key='ford'+str(serial).zfill(3)
                    f=dict(id=key,name='津口 '+key[4:],source=[n,len(r['cross'])],ends=ends,track=track,members=[],
                           evidence='图上选定',location='推定',refs=['DEM'],
                           reason='按扩宽后的水陆交界设置两岸津头。编号用于接路规划，实际古津位置待考。')
                    registry[key]=f
                f['members'].append([n,len(r['cross'])])
                current.update(ford=key,kind='津口')
                if key=='ford132':current['huai']=True
            r['cross'].append(current)
        for k,canal in future.items():
            for p in get_parts(line.intersection(canal)):
                if not p.is_empty:r['cross'].append(dict(p=[list(p.coords[0])],kind='开渠后复核',event=k))
    for n,r in enumerate(d['roads']):add(n,r)
    d['fords']=registry
    for e in d['epochs']:
        live=set()
        reserved=set()
        for n in e['roads']:
            r=d['roads'][n]
            dates=d['ports'][r['dst']].get('dates') if r.get('pier') else None
            later=dates and all(tuple(d['canals'][k]['opens'])>divmod(e['date'],100) for k in dates)
            (reserved if later else live).update(c['ford'] for c in r['cross'] if 'ford' in c)
        e.update(fords=sorted(live),reservedFords=sorted(reserved-live))
    print('ford inventory',len(registry),'retained',len(set(old)&set(registry)),'retired',sorted(set(old)-set(registry)))
    print('Huai',registry.get('ford132',{}).get('members'))

def named():
    links={}
    for ident in ['baima','yanjin','cangting']:
        s=d['studies'][ident]
        track=ferry(s)
        assert track,ident
        s.update(priorEnds=s['ends'],ends=[track[0],track[-1]],track424=track,
            action='沿原渡线重查扩宽后两岸，津头与接线为示意。',km=round(km(track),1))
        for l in s['links']:
            a=s['ends'][l['side']]
            # Use an all-opening trunk on the same dry bank. A widened
            # main stem may now separate a landing from its old junction.
            root=ij(a)
            lo,box=window(np.array([root]),490)
            groups,_=nd.label(wet[box]==0)
            region=groups[tuple(root-lo)]
            permanent=set.intersection(*(set(e['roads']) for e in d['epochs']))
            paths=[(r['id'],r['p']) for n,r in enumerate(d['roads']) if n in permanent and not r.get('pier')]
            paths.extend((k,v)for k,v in links.items() if k==l['target'])
            options=[]
            for key,p in paths:
                if np.min(np.linalg.norm(np.subtract(p,a),axis=1))>70:continue
                candidates=sample(p)[::5]
                rc=ij(candidates)-lo
                ok=((rc>=0)&(rc<groups.shape)).all(1)
                candidates=candidates[ok][groups[tuple(rc[ok].T)]==region]
                if not len(candidates):continue
                dist=np.linalg.norm(candidates-a,axis=1)
                options.append((dist.min()+(0 if key==l['target'] else 4),key,candidates[dist.argmin()].tolist()))
            for _,target,b in sorted(options):
                path=costpath(a,b,l['points'],'dry',90)
                if path and not list(runs(path)):break
            else:raise ValueError((ident,l['target'],a,options[:3]))
            l.pop('vertex',None)
            l.update(target=target,points=path,km=round(km(path),1))
            links[l['id']]=path
            print('named',ident,l['target'],l['km'])

def roads():
    tracks={k:ferry(f) for k,f in d['fords'].items()}
    for n,r in enumerate(d['roads']):
        reroute(r,tracks)
    from repair import trim,share,smooth_legs
    for r in d['roads']:trim(r)
    share()
    for r in d['roads']:smooth_legs(r)
    for i in d['valleys']:
        r=d['roads'][i]
        line=LineString(r['p'])
        r['priorControls']=r['controls']
        r['controls']=[[name,list(line.interpolate(line.project(Point(q))).coords[0])] for name,q in r['controls']]
    print('rerouted',sum(r['method']=='4.24' for r in d['roads']))
    crosswalk()
    named()

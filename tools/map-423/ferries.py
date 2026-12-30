"""Choose a single pair of landings per compatible bank pair, including across openings."""
from geography import *
from shapely.ops import substring
from collections import defaultdict

def access(road,at,bank,reverse,backup,limit):
    # Cut upstream of the previous landing to avoid returning along the road.
    for step in (1.3,.8,.45,.22,.09,.04,.01,.002):
        if step>=limit:continue
        t=at+(step if reverse else -step)
        q=road.interpolate(t).coords[0]
        test=[list(q),bank]
        if not cells(wet,sample(test)).any():return t,test
    return at,backup

def choose(d):
    records=[]
    for n,r in enumerate(d['roads']):
        for j,c in enumerate(r['cross']):
            if c['kind']!='津渡候选':continue
            ends=np.asarray(c['p'])
            # Short crossing, low slope at both ends. Preserve the actual course
            # through the water instead of cutting a chord across a river bend.
            road=LineString(r['p'])
            a,b=[road.project(Point(q)) for q in ends]
            assert a<b and not cells(wet,ends).any(),(n,j)
            track=np.round(substring(road,a,b).coords,6).tolist()
            track[0],track[-1]=c['p']
            score=km(track)+.016*float(cells(grade,ends).sum())
            records.append((score,n,j,c,ends,track,a,b))
    groups=[]
    edits=defaultdict(list)
    for _,n,j,c,ends,track,a,b in sorted(records,key=lambda rec:rec[:3]):
        best=None
        for f in groups:
            for reverse in (False,True):
                pair=np.asarray(f['ends'][::-1] if reverse else f['ends'])
                delta=np.linalg.norm(ends-pair,axis=1)
                if delta.max()>1.25 or np.linalg.norm(ends.mean(0)-pair.mean(0))>1:continue
                if np.dot(ends[1]-ends[0],pair[1]-pair[0])<=0:continue
                links=[]
                for x,y in zip(ends,pair):
                    path=[x.tolist(),y.tolist()]
                    if cells(wet,sample(path)).any():
                        try:path=route(path,'dry')
                        except ValueError:break
                        if cells(wet,sample(path)).any() or km(path)>6:break
                    links.append(path)
                if len(links)==2 and (best is None or delta.sum()<best[0]):
                    best=(delta.sum(),f,reverse,links)
        if best:
            _,f,reverse,links=best
            center=f['track'][::-1] if reverse else f['track']
            road=LineString(d['roads'][n]['p'])
            gaps=[road.project(Point(t)) for other in d['roads'][n]['cross'] if other!=c for t in other['p']]
            left,pre=access(road,a,center[0],False,links[0],(a-max([x for x in gaps if x<a] or [0]))*.45)
            right,post=access(road,b,center[-1],True,links[1],(min([x for x in gaps if x>b] or [road.length])-b)*.45)
            part=pre[:-1]+center+post[-2::-1]
            candidate=LineString([*substring(road,0,left).coords[:-1],*part[:-1],*substring(road,right,road.length).coords])
            if candidate.is_simple or not road.is_simple:
                edits[n].append((left,right,part))
            else:
                best=None  # A short jog around a backwater would loop over itself.
        if best is None:
            key='ford'+str(len(groups)+1).zfill(3)
            f=dict(id=key,name='津口 '+key[4:],ends=c['p'],track=track,members=[],source=[n,j],
                   evidence='图上选定',location='推定',refs=['DEM'],
                   reason='按两岸位置、过河距离与岸坡择一。相邻道路通过陆侧接线共用，编号仅供规划。')
            groups.append(f)
            reverse=False
        f['members'].append([n,j])
        c.update(kind='津口',ford=f['id'],p=f['ends'][::-1] if reverse else f['ends'])
    for n,changes in edits.items():
        r=d['roads'][n]
        original=LineString(r['p'])
        new=[]
        last=0
        for a,b,part in sorted(changes):
            assert a>=last
            new.extend(substring(original,last,a).coords[:-1])
            new.extend(part[:-1])
            last=b
        new.extend(substring(original,last,original.length).coords)
        r['p']=[list(v) for i,v in enumerate(new) if i==0 or not np.allclose(v,new[i-1],rtol=0,atol=1e-7)]
        profile(r)
    d['fords']={f['id']:f for f in groups}
    print('crossing records',len(records),'selected',len(groups),'shared',sum(len(t['members'])>1 for t in groups),'roads adjusted',len(edits))
    for e in d['epochs']:
        live=set()
        reserved=set()
        for i in e['roads']:
            r=d['roads'][i]
            dates=d['ports'][r['dst']].get('dates') if r.get('pier') else None
            later=dates and all(tuple(d['canals'][k]['opens'])>divmod(e['date'],100) for k in dates)
            (reserved if later else live).update(c['ford'] for c in r['cross'] if 'ford' in c)
        e['fords']=sorted(live)
        e['reservedFords']=sorted(reserved-live)
        if e['date']==20810:print('208 sites',len(live),'reserved',len(e['reservedFords']))

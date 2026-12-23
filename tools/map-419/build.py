"""Offline GIS overlay for the 208 survey. Never edit the frozen chart."""
import json,gzip,sys
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy import ndimage as nd
from shapely import LineString
sys.path.insert(0,'tools/map-414')
from access import profile,spacing,geo,spans,smooth
from plan import trace

out=Path('build/m419/public')
out.mkdir(parents=True,exist_ok=True)
def save(name,obj):
    (out/name).write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')))
d=json.loads(Path('build/m418/public/atlas.json').read_text())
roads={r['id']:r for r in d['trunks'] if r.get('surveySheet')=='d22'}
ports={s['id']:s['new'] for s in d['studies'] if 'new' in s}
origin=np.array([1092,270])
def grid(ps):return (np.array(ps)-origin)*8
def xy(ps):return (np.array(ps)/8+origin).round(6).tolist()
raw=gzip.decompress(Path('build/m416/public/d22.bin').read_bytes())
n=1440*1248
z=np.frombuffer(raw,'<i2',n).reshape(-1,1248)
slope=np.frombuffer(raw,'<u2',n,n*2).reshape(z.shape)*.1
wet=np.frombuffer(raw,'u1',n,n*6).reshape(z.shape)
regions,_=nd.label(1-wet)
metric=spacing(270,1440)
def cell(p):return tuple(np.array(p).astype(int)[::-1])
def banks(r,c):
    ps=grid(r['points'])
    j=np.argmin(np.linalg.norm(ps-grid(c['points']).mean(axis=0),axis=1))
    def land(vs):return next(int(regions[cell(p)]) for p in vs if regions[cell(p)])
    return sorted([land(ps[:j+1][::-1]),land(ps[j:])])

rows={}
clusters={}
for r in roads.values():
    for c in r['crossings']:
        if c['kind']!='pending':continue
        i=len(rows)+1
        mid=np.mean(c['points'],axis=0)
        pair=banks(r,c)
        key=next((k for k,(p,b) in clusters.items() if np.linalg.norm(p-mid)<.09 and b==pair),i)
        clusters.setdefault(key,(mid,pair))
        rows[i]=(r,c,key)
assert len(rows)==48 and len(clusters)==32
print('bank pairs and centres',len(rows),'->',len(clusters))
def road(i):return rows[i][0]['points']
for r in roads.values():
    r['baseline']=r['points'][:]
    r['baselineKm']=r['km']

# Reuse continuous runs of vertices from the earlier surveyed trunk.
# Intervals include both dry approaches and are anchored to the frozen 4.18 ids.
def share(dst,first,src,start,stop,step=1):
    segment=road(src)[start:stop:step]
    assert segment and first+len(segment)<=len(road(dst))
    road(dst)[first:first+len(segment)]=segment
# The two eastbound roads take the Hejian port approach across the first channel.
road(20)[:36]=ports['hejian']['road'][:36]
share(43,0,20,0,129)
share(35,1,13,1,77)
share(36,0,29,183,94,-1)
share(47,0,4,341,211,-1)
share(46,217,48,117,137)
# The Changshan corridor and Julu lead-in cross the same stream just south
# of the fork. Stay on the Julu road until its west bank and ease away.
assert clusters[2][1]==clusters[17][1]
def curve(a,b,c,e,n):
    t=np.linspace(0,1,n+1)[1:-1,None]
    return ((1-t)**3*np.array(a)+3*t*(1-t)**2*b+3*t**2*(1-t)*c+t**3*e).round(6).tolist()
a=road(17)[:6:-1]
b=road(2)[190:]
road(2)[:]=a+curve(a[-1],[1113.58,371.9],[1112.95,372.78],b[0],23)+b
print('Julu west bank',clusters[2][1],'combined 02/17/18')

# Port-based proposals. Reuse the full land road and pier, then take the
# first opposite bank along a surveyed bearing. Do not cross an island.
bank=nd.distance_transform_edt(1-wet)
cost=np.where(wet,np.inf,1+.105*slope+.013*slope**2+2*np.exp(-bank/3))
def landing(i,name,reverse,j,angle):
    t=rows[i][0]
    ps=t['points'][::(-1 if reverse else 1)]
    port=ports[name]
    pier=port['pier']
    assert ps[0]==port['road'][0] and port['road'][-1]==pier[0]
    a,b=grid([pier[0],pier[-1]])
    u=np.deg2rad(angle)
    v=np.array([[np.cos(u),-np.sin(u)],[np.sin(u),np.cos(u)]])@(b-a)
    target=grid(ps[j])
    for k in range(1,401):
        p=b+v*k/(4*np.linalg.norm(v))
        if regions[cell(p)]:break
    assert regions[cell(p)]==regions[cell(target)]!=0,(name,p,target)
    ends={cell(p):p,cell(target):target}
    path=trace(cost,np.zeros_like(wet,bool),cell(p),cell(target),ends)
    dry=xy(smooth(path,set(ends),ends,wet,bank))
    dry[-1]=ps[j]
    route=port['road']+pier[1:]+dry+ps[j+1:]
    t['points']=route[::-1] if reverse else route
    t['accessSite']=name
    print(i,name,'bank',dry[0],'approach',len(dry),'vertices')
landing(19,'qinghe-west',True,len(road(19))-121,20)
landing(24,'bohai',True,len(road(24))-301,35)
landing(28,'lu',True,len(road(28))-119,-22)
landing(39,'yan',False,66,0)

byCrossing={id(c):i for i,(_,c,_) in rows.items()}
sites={}
for r in roads.values():
    ps=r['points']
    assert LineString(ps).is_simple,r['id']
    pieces=list(spans(grid(ps),wet))
    assert len(pieces)==len(r['crossings']),(r['id'],len(pieces))
    if ps!=r['baseline']:
        r.update(profile(grid(ps),z,slope,metric))
        print(r['id'],r['baselineKm'],'->',float(r['km']))
    for c,piece in zip(r['crossings'],pieces):
        i=byCrossing.get(id(c))
        if not i:continue
        key=rows[i][2]
        if key==17:key=2
        node=sites.setdefault(key,dict(id='ford-%02d'%key,points=xy(piece),members=[]))
        pts=xy(piece)
        assert node['points'] in (pts,pts[::-1]),(key,i,node['points'][0],pts[0])
        node['members'].append(dict(number=i,road=r['id'],original=c['points']))
        c.update(points=pts,review=node['id'])
    if r['baseline']==ps:
        del r['baseline'],r['baselineKm']
print('unique wet corridors',len(sites))

from evidence import notes,sources
assert notes.keys()==sites.keys()
for key,(title,date,url) in sources.items():
    d['sources'][key]=dict(title=title,date=date,url=url)
features=[]
def feature(ps,**props):
    features.append(dict(type='Feature',properties=props,geometry=dict(type='LineString',coordinates=geo(ps))))
for key,node in sites.items():
    name,confidence,refs,reason,action=notes[key]
    ids=[m['road'] for m in node['members']]
    code={19:'qinghe-west',24:'bohai',28:'lu',39:'yan',15:'jinan',20:'hejian'}.get(key)
    status='港侧拟渡' if key in (19,24,28,39) else '接港路待核' if code else '渡水走廊' if key==41 else '方式待核'
    node.update(name=name,evidence=confidence,location='低',refs=refs.split(),reason=reason,action=action,status=status,port=code)
    numbers=[m['number'] for m in node['members']]
    feature(node['points'],kind='review',id=node['id'],name=name,status=status,evidence=confidence,location='低',
            roads=ids,occurrences=numbers,reason=reason,action=action,sources=[d['sources'][k]['url'] for k in node['refs']])
    print(node['id'],name,numbers,status,confidence,refs)

# Index undirected edges once, then cut runs only at changes of membership.
# A later road can use an earlier trunk without reclassifying it as post-208.
def edge(a,b):return tuple(sorted((tuple(a),tuple(b))))
owners=defaultdict(list)
for key,r in roads.items():
    for a,b in zip(r['points'],r['points'][1:]):owners[edge(a,b)].append(key)
    feature(r['points'],kind='road',road=key,km=float(r['km']),since=r.get('since'),until=r.get('until'))
    for c in r['crossings']:
        if not c.get('review'):feature(c['points'],kind=c['kind'],site=c['site'],road=key)
segments=[]
seen=set()
for key,r in roads.items():
    last=None
    for a,b in zip(r['points'],r['points'][1:]):
        e=edge(a,b)
        if e in seen:
            last=None
            continue
        seen.add(e)
        ids=owners[e]
        if last!=ids:
            segments.append(dict(roads=ids,points=[a],later=all('since' in roads[k] for k in ids)))
            last=ids
        segments[-1]['points'].append(b)
for seg in segments:
    if len(seg['roads'])>1:feature(seg['points'],kind='shared',roads=seg['roads'],later=seg['later'])
d['reviews']=list(sites.values())
d['segments']=segments
save('atlas.json',d)
save('survey419.geojson',dict(type='FeatureCollection',features=features))
print('split segments',len(segments),'shared',sum(len(s['roads'])>1 for s in segments),'features',len(features))

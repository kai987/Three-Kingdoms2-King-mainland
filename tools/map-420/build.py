"""Build navigable GIS junctions without opening new campaign routes."""
from pathlib import Path
import json
import numpy as np

out=Path('build/m420/public')
out.mkdir(parents=True,exist_ok=True)
d=json.loads(Path('build/m419/public/atlas.json').read_text())
lanes=d['lanes']
canal='117.2,39.87:118.72,39.7'
yan='936,84:943,109'
north='943,109:978,73'
river='956,135:936,84'
sea='1017,177:1071,157'
west='943,109:117.2,39.87'
east='118.72,39.7:xin-sea'
south='956,135:943,109'
bay='1017,177:xin-sea'
liao='xin-sea:1071,157'
def curve(start,parts):
    ps=[start]
    t=np.linspace(0,1,33)[1:,None]
    for b,c,end in parts:
        line=(1-t)**3*ps[-1]+3*(1-t)**2*t*b+3*(1-t)*t**2*c+t**3*end
        ps.extend(line.round(6).tolist())
    return ps

# The two former lines to Yan followed the same channel with different
# sampling. Retain one shared path north of the existing Quan canal fork.
before={k:lanes.pop(k) for k in (river,sea)}
lanes[south]=before[river][:14]+[lanes[yan][-1]]
lanes[bay]=before[sea][:10]
lanes[liao]=before[sea][9:]
split={river:[[south,False],[yan,True]],sea:[[bay,False],[liao,False]]}
for v in d['voyages']:
    parts=[]
    for k,rev in v['parts']:
        if k not in split:
            parts.append([k,rev])
        else:
            parts.extend([[s,not r] for s,r in split[k][::-1]] if rev else split[k])
            print('split',v['id'],k)
    v['parts']=parts
lanes[west]=curve(lanes[yan][-1],[
    ([1164.04,315.25],[1164.98,316.42],[1166.31,317.55]),
    ([1167.95,318.94],[1168.42,319.69],[1171.75,319.61]),
    ([1174.34,319.55],[1176.74,319.21],[1178.15,317.23]),
    ([1179.52,315.31],[1179.38,312.82],[1180.56,311.09]),
    ([1181.04,310.38],[1181.77,308.93],lanes[canal][0])])
lanes[east]=curve(lanes[canal][-1],[
    ([1217.78,315.02],[1217.96,315.76],[1218.27,316.50]),
    ([1218.64,317.38],[1219.29,318.68],[1219.50,319.55]),
    ([1219.81,320.84],[1219.32,321.99],[1219.15,323.12]),
    ([1218.86,325.05],[1219.32,326.64],lanes[bay][-1])])
def length(ps):
    a=np.array(ps)/[26,-30]+[72,50]
    delta=np.diff(a,axis=0)
    delta[:,0]*=np.cos(np.deg2rad((a[:-1,1]+a[1:,1])/2))
    return round(float(np.linalg.norm(delta,axis=1).sum()*111.32),1)
route=[west,canal,east]
km=[length(lanes[k]) for k in route]
d['xinhe']=dict(route=route,km=km,west=[yan,north,south],east=[bay,liao],
                 original=before,split=split,ports=next(v['stops'] for v in d['voyages'] if v['id']=='historical_canal_xin'))
def save(name,obj):
    (out/name).write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')))
features=[]
def add(ps,**props):
    typ='Point' if np.ndim(ps)==1 else 'LineString'
    coords=(np.asarray(ps)/[26,-30]+[72,50]).round(8).tolist()
    features.append(dict(type='Feature',geometry=dict(type=typ,coordinates=coords),properties=props))
for k in [yan,north,south,*route,bay,liao]:
    a,b=k.split(':')
    add(lanes[k],edge=k,start=a,end=b,km=length(lanes[k]),bothWays=True,
        kind='proposal' if k in (west,east) else 'canal' if k==canal else 'existing')
for k,name in zip([west,canal,east,liao],['西侧航道汇合点','渔阳新河港','右北平港','外海汇合点']):
    add(lanes[k][0],node=k.split(':')[0],name=name)
print('west, canal, east km',km)
save('atlas.json',d)
save('xinhe.geojson',dict(type='FeatureCollection',features=features))

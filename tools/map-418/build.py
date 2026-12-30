"""Publish the integrated GIS proposal without changing the game registry."""
import gzip,json,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,'tools/map-414')
from access import profile,spacing,geo

out=Path('build/m418/public')
out.mkdir(parents=True,exist_ok=True)
d=json.loads(Path('build/m417/public/atlas.json').read_text())
chart=json.loads((out.parent/'chart.json').read_text())
b=chart['b']
inner,outer=b['inner'],b['outer']
port=d['ports'][outer]
b['oldRoad']=port['points']
b['oldPort']=port['position']
b['before']={k:d['lanes'][k] for k in chart['lanes'] if k in d['lanes']}
d['lanes'].update(chart['lanes'])
d['bohai']=b
port.update(study='bohai-sea',position=b['berth'],points=b['road']+[b['berth']])
raw=gzip.decompress(Path('build/m416/public/d22.bin').read_bytes())
n=1440*1248
z=np.frombuffer(raw,'<i2',n).reshape(-1,1248)
slope=np.frombuffer(raw,'<u2',n,n*2).reshape(-1,1248)*.1
metric=spacing(270,1440)
def stats(points):return profile((np.array(points)-[1092,270])*8,z,slope,metric)
new=dict(road=b['survey'],pier=[b['bank'],b['berth']],bridges=[],**stats(b['survey']))
fluvial=next(s for s in d['studies'] if s['id']=='bohai')
fluvial['name']='渤海内河港'
b['km']={k:stats(b[k])['km'] for k in ('river','south','road','survey')}
d['studies'].append(dict(id='bohai-sea',registry=outer,kind='sea',name='渤海海港',city='渤海',title='渤海海港 · 河海联运',
 evidence='区域参考',location='低',action='移至河口南岸，接通渤海内河港',
 reason='沿东汊由内河港到河口南岸，出港后汇入章武方向的外海航线。城址至海港走陆路，岸边短栈桥接泊位。',
 caveat='海港为剧本规划点。下列资料仅供区域水系参考，不能据此认定古港遗址。原图紫线是旧图标接驳，末段曾进入海面。',
 refs=fluvial['refs'],new=new,game=b['oldRoad']))
features=[]
def feature(kind,ps,**kw):
    features.append(dict(type='Feature',properties=dict(kind=kind,**kw),geometry=dict(
        type='Point' if np.ndim(ps)==1 else 'LineString',coordinates=geo(ps))))
for k in ('bank','berth','merge','split','oldPort','oldRoad','survey','road','river','south'):
    feature(k,b[k])
feature('pier',new['pier'])
feature('inner',d['ports'][inner]['position'])
feature('city',d['towns']['bohai']['xy'])
for k,ps in chart['lanes'].items():
    if k in b['before']:feature('voyage',ps,key=k)
def write(file,data):(out/file).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
from roads import add_roads
add_roads(d,z,slope,np.frombuffer(raw,'u1',n,n*6).reshape(-1,1248),metric,out)
write('atlas.json',d)
write('bohai.geojson',dict(type='FeatureCollection',features=features))
print('old',geo(b['oldPort']),'berth',geo(b['berth']),'bank',geo(b['bank']))
print('km',b['km'],'features',len(features))

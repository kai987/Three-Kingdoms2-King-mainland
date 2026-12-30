"""Combine the native EQC layers. Preserve both source grids and all versions."""
from pathlib import Path
import gzip,json,sys
import numpy as np
from scipy import ndimage as nd
from skimage.graph import MCP_Geometric
sys.path.insert(0,'tools/map-414')
from access import bank_cells,profile,smooth,spacing,spans,geo

root=Path('build')
out=root/'m416/public'
out.mkdir(exist_ok=True,parents=True)
def read(file):
    return json.loads((root/file).read_text())
def eq(coords):
    return np.round((np.asarray(coords)-[72,50])*[26,-30],6).tolist()
data=read('m416/registry.json')
data['sources']=read('m411/public/catalog.json')['sources']
data['history']=read('m411/public/catalog.json')['records']
data['historyShapes']=[dict(id=f['properties']['id'],role=f['properties']['role'],
                            type=f['geometry']['type'],points=eq(f['geometry']['coordinates']))
                       for f in read('m411/public/history.geojson')['features']]
data['legacy']=read('m410/public/network.json')
data['legacy']['roads']=[r['d'] for r in data['legacy']['roads']]
survey=json.loads(Path('docs/verification/map-d22/survey.json').read_text())
data['legacy']['waterways']=survey['channels']+survey['lanes']
data['sheets']={}
data['studies']=[]
data['trunks']=[]
data['sources']['S13']=dict(title='《水经注》卷十三 · 㶟水',date='北魏追述',
 url='https://zh.wikisource.org/wiki/水經注/13',note='叙蓟县故城与城南水流的相对位置，不能确定潞水泊位。')
for k in ['han','d22']:
    d=read('m415/public/'+k+'.json')
    data['sources'].update(d['sources'])
    data['studies']+=d['sites']
    data['trunks']+=read('m414/public/'+k+'.json')['routes']
    data['sheets'][k]={p:d[p] for p in ['width','height','origin','notice']}
    buf=gzip.decompress((root/('m415/public/'+k+'.bin')).read_bytes())
    n=d['height']*1248
    z=np.frombuffer(buf,'<i2',n).reshape(-1,1248).astype(float)
    slope=np.frombuffer(buf,'<u2',n,n*2).reshape(-1,1248)*.1
    wet=np.frombuffer(buf[-n:],'u1').reshape(-1,1248)
    relief=nd.maximum_filter(z,(7,7))-nd.minimum_filter(z,(7,7))
    tpi=z-nd.gaussian_filter(z,3)
    cut=np.maximum(35,relief*.22)
    form=np.select([(relief>=90)&(tpi>cut),(relief>=90)&(tpi< -cut),
                    (relief>=250)|(slope>=15),(relief>=90)|(slope>=5),
                    (relief>=30)|(slope>=2)],[5,6,4,3,2],1)
    extra=relief.astype('<u2').tobytes()+form.astype('u1').tobytes()
    (out/(k+'.bin')).write_bytes(gzip.compress(buf+extra,mtime=0))

# Search the enlarged northern sheet from the registered city, not the displaced artwork.
origin=np.array(d['origin'])
pixel=lambda p:(np.asarray(p)-origin)*8
world=lambda p:np.round(np.asarray(p)/8+origin,6).tolist()
bank=nd.distance_transform_edt(1-wet)
depth=nd.distance_transform_edt(wet)
cost=1+.18*slope+.018*slope**2+np.clip(tpi/38,0,5)+2*np.exp(-bank/2)
cost[wet>0]=np.inf
metric=spacing(origin[1],len(z))
for key,name,code in [('yan@936,84','燕郡港','yan'),('yuyang@978,73','渔阳北港','yuyang-north')]:
    p=data['ports'][key]
    town=data['towns'][p['id']]
    src=pixel(town['xy'])
    berth=pixel(p['position'])
    start=src.astype(int)[::-1]
    assert wet[tuple(berth.astype(int)[::-1])] and not wet[tuple(start)]
    cells=bank_cells(berth,src,wet,depth)
    box=np.array([start,*cells])
    lo=np.maximum(0,box.min(0)-70)
    hi=np.minimum(wet.shape,box.max(0)+71)
    solver=MCP_Geometric(cost[lo[0]:hi[0],lo[1]:hi[1]])
    goals=np.array(cells)-lo
    totals,_=solver.find_costs([start-lo],goals)
    scores=totals[tuple(goals.T)]+2.8*np.linalg.norm(np.array(cells)[:,::-1]+.5-berth,axis=1)
    assert np.isfinite(scores.min()),code
    path=[tuple(pt) for pt in np.array(solver.traceback(goals[scores.argmin()]))+lo]
    anchors={path[0]:src,path[-1]:np.array(path[-1][::-1])+.5}
    leg=smooth(path,set(anchors),anchors,wet,bank)
    pier,=spans(np.array([berth,leg[-1]]),wet)
    land=np.vstack([leg,pier[-1]])
    assert not list(spans(land,wet))
    new=dict(road=world(land),pier=world(pier[::-1]),bridges=[],**profile(land,z,slope,metric))
    why='208 年剧本以此衔接章武、渔阳。旧分幅仅至北纬 40°，本泊位越过北界。按蓟城登记点重算北向到岸道路。' if code=='yan' else '燕郡水路在此接渔阳。与南侧通向右北平的新河泊位分列，两处共用渔阳登记城址。'
    data['studies'].append(dict(id=code,registry=key,kind='river',title=name,name=name,city=town['name'],
        evidence='中',location='低',reason=why,action='补入北扩图幅',refs=['W1','S14','S13'],
        caveat='史料支持区域水运背景，未确定此处在 208 年有同名码头。原线从游戏图标出发，建议路从登记城址出发。',new=new,game=p['points']))
    print(code,'land km',new['km'],'berth',geo(p['position']),'landing',geo(new['pier'][0]))
for s in data['studies']:
    if s.get('registry')=='yuyang@117.2,39.87':s['name']='渔阳新河港'
    if 'registry' in s:
        assert s['registry'] in data['ports']
        data['ports'][s['registry']]['study']=s['id']
print('sheets',len(data['sheets']),'trunks',len(data['trunks']),'studies',len(data['studies']),'history',len(data['historyShapes']))
(out/'atlas.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
features=[]
for s in data['studies'][-2:]:
    r=s['new']
    for kind,points in [('city',r['road'][0]),('port',r['pier'][-1]),('landing',r['pier'][0]),
                        ('road',r['road']),('pier',r['pier']),('game',s['game'])]:
        features.append(dict(type='Feature',properties=dict(id=s['registry'],name=s['name'],kind=kind,
           evidence=s['evidence'],location=s['location'],refs=s['refs']),geometry=dict(
           type='Point' if np.ndim(points)==1 else 'LineString',coordinates=geo(points))))
(out/'additions.geojson').write_text(json.dumps(dict(type='FeatureCollection',features=features),ensure_ascii=False))

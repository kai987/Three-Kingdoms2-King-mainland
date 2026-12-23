"""Crosswalk of the registered navigation graph to the 208 natural channels."""
from geography import *
from shapely.ops import substring
from collections import defaultdict
import copy
BASE=Path('build/m423/public')
OUT=Path('build/m424/public')
OUT.mkdir(parents=True,exist_ok=True)
d=read(BASE/'national.json')
h=read('build/m422/public/water208.json')
with rasterio.open(BASE/'national.tif') as tif:wet[:]=tif.read(6)
oldwet=wet.copy()
# Registry "min" is the Min of Shu, not the coastal Min of Fujian.
named=dict(yangtze='jiang',yellow='yellow',gan='gan',pengli_out='gan',wei='r178',
           xiang='r198',han='han',min='r182',jialing='r186',fu='r188',yuan='r196',
           wo='r156',pearl='xi',huai='huai')
matches={
 'yellowUp':'292,278:428,112','jiang':'288,597:335,602','r64':'560,755:611,793',
 'r124':'945,286:966,340 966,340:1006,354 1006,354:1031,375',
 'r154':'822,328:966,340','r155':'835,341:875,347 875,347:1006,354',
 'r156':'822,343:892,366 115.78,33.85:892,366',
 'r153':'767,359:881,398 881,398:894,392','r159':'828,400:856,417',
 'huai':'894,392:945,381 856,417:894,392 1031,375:996,379',
 'r157':'980,412:945,381','r125':'1058,532:1115,501 1115,501:1131,503',
 'hun':'1205,23:1175,82','r133':'1175,82:1198,83','r134':'1001,287:1006,354',
 'qinghe':'836,249:863,224 863,224:941,165','hutuo zhang':'831,198:879,168',
 'shared':'879,168:956,135 941,165:992,184','r139':'956,135:933,141 898,136:933,141',
 'r142':'956,135:943,109 936,84:943,109 943,109:117.2,39.87',
 'luan':'118.72,39.7:xin-sea',
 '渠 · 邗沟':'1031,375:1093,397','渠 · 白沟':'812,277:836,249',
 '渠 · 平虏':'855,166:898,136','渠 · 泉州':'943,109:978,73',
 '湖 · 太湖联络':'1115,501:1135,461','湾 · 珠江口':'737,796:796,824'}
ids={edge:name for name,edges in matches.items() for edge in edges.split()}
def prepare():
    links=defaultdict(list)
    ledger={}
    for k,l in d['paths'].items():
        if l['kind']!='river':continue
        key=ids[k] if k in ids else named[l['river']]
        ledger[k]=key
        if '·' not in key:
            for river in key.split():links[river].append(k)
    # Lower Liao leads to the mouth; original upper reach no longer carries Xuantu traffic.
    # Only the registered junction is a common point. Do not widen the upper Liao.
    river=d['hun']
    h['sources']['Hun423']=d['sources']['HN']|dict(date='现代地形')
    h['items'].append(dict(id='hun',name='浑河',kind='river',rank=2,method='4.23 河谷推定',
        refs=['Hun423'],evidence='中',location='低',old=[],anchors=[],note=river['reason'],
        p=xy(river['p']),widths=[dict(relative=.875,modern_m=None,ids=[]) for _ in range(3)],
        width_note='4.23 浑河按七格水面折算。'))
    records={}
    for v in h['items']:
        k=v['id']
        if k not in links:continue
        assert v['kind']=='river'
        line=LineString([project(*p) for p in v['p']])
        parts=[]
        for i,w in enumerate(v['widths']):
            w['base']=w['relative']
            w['relative']=round(3*w['base'],4)
            segment=substring(line,i/3,(i+1)/3,normalized=True)
            parts.append(dict(p=np.round(segment.coords,6).tolist(),base=w['base'],width=w['relative']))
        v.update(multiplier=3,lanes=links[k])
        records[k]=dict(name=v['name'],parts=parts,lanes=links[k],refs=v['refs'])
    assert set(records)==set(links)
    d['channels']=records
    d['laneIndex']=ledger
    print('classified',len(ledger),'natural rivers',len(records),'separate waterways',sum('·' in v for v in ledger.values()))
    return records

def enlarge():
    # One relative width unit per survey unit, 8 cells. Rasterize buffered
    # polylines by pixel centre, retaining pre-existing mouths and lake water.
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    bands=[]
    for k,v in prepare().items():
        for t in v['parts']:
            bands.append(LineString(t['p']).buffer(t['width']/2,quad_segs=12))
    # Invert map y for the north-up raster transform.
    rasterize(bands,out=wet,transform=from_origin(312,0,.125,-.125),default_value=1)
    print('added cells',int(((wet==1)&(oldwet==0)).sum()))
    towns={tuple(c['xy']):k for e in d['epochs'] for k,c in e['active'].items()}
    affected=[(p,k) for p,k in towns.items() if cells(wet,p)]
    print('seats intersecting',len(affected),[k for p,k in affected])
    return affected

def protect(affected):
    # Taper the expansion on the city side, never remove any pre-existing
    # navigable cell. Follow the old dry bank out to connected dry land.
    for p,k in affected:
        start=ij(p)
        if not cells(wet,p):continue
        lo,box=window(np.array([start]),155)
        old=oldwet[box]
        new=wet[box]
        dist=nd.distance_transform_edt(~old.astype(bool))
        cost=np.where(old,np.inf,1+4/(1+dist))
        a=start-lo
        land=nd.minimum_filter((new==0).astype('u1'),9)
        candidates=np.argwhere(land)
        scores=np.linalg.norm(candidates-a,axis=1)
        labels,_=nd.label(old==0)
        scores[labels[tuple(candidates.T)]!=labels[tuple(a)]]=np.inf
        assert scores.min()<np.inf,k
        path,_=route_through_array(cost,a,candidates[scores.argmin()],fully_connected=False)
        mask=np.zeros_like(new)
        for i,cell in enumerate(path):
            cv2.circle(mask,tuple(cell[::-1]),min(38,9+int(.65*i)),1,-1)
        new[(mask==1)&(old==0)]=0
    wet[oldwet!=0]=oldwet[oldwet!=0]
    assert not any(cells(wet,p) for p,k in affected)
    print('new water',np.sum((wet>0)&(oldwet==0)))

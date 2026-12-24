"""Update Map 5.10's local atlas with the current game roads and the visible bank delta."""
from pathlib import Path
import json,shutil,sqlite3
import fiona,numpy as np
from rasterio.features import shapes
from rasterio.transform import Affine
from shapely.geometry import mapping,shape,LineString
z=Path('build/m511')
src=Path('docs/verification/map-510/atlas')
out=Path('build/m503/public/map510')
roadfile=Path('game/map-gis-data.js')
a=json.loads(roadfile.read_text().split('GameGISData=')[1].strip()[:-1])
db=z/'world.gpkg'
shutil.copyfile(src/'world.gpkg',db)
slope=np.memmap('build/m426/slope.raw','<u2','r',shape=(14400,14976))
changed={int(s.split('\t')[0]) for s in (z/'merges.tsv').read_text().splitlines()[1:]}
features=[]
with fiona.open(src/'world.gpkg',layer='roads') as old:
    schema=old.schema
    with fiona.open(db,'w',driver='GPKG',layer='roads',schema=schema,crs='EPSG:4326') as dst:
        for row in old:
            meta=dict(row.properties)
            i=int(meta['key'])
            u,v,parts,pier=a['roads'][i]
            assert u==meta['src'] and v==meta['dst'],(i,u,v,meta)
            p=[]
            for _,paths in parts:
                for pt in paths:
                    if not p or pt!=p[-1]:p.append(pt)
            q=np.asarray(p)
            geo=LineString([(x/26+72,50-y/30) for x,y in p])
            assert all(np.linalg.norm(np.subtract(geo.coords[j],row.geometry.coordinates[j]))<.00001 for j in (0,-1)),i
            if i in changed:
                da=np.diff(q,axis=0)
                km=np.hypot(da[:,0]*4.28*np.cos(np.radians(50-q[:-1,1]/30)),da[:,1]*3.70).sum()
                d=np.r_[0,np.linalg.norm(da,axis=1).cumsum()]
                s=np.linspace(0,d[-1],int(d[-1]*32)+2)
                x,y=[(np.interp(s,d,col)*8).astype(int) for col in q.T]
                meta.update(km=round(float(km),1),grade=round(float(slope[y,x].mean()/10),1),method='5.11')
            dst.write(dict(properties=meta,geometry=mapping(geo)))
            features.append(dict(geometry=mapping(geo.simplify(.014)),properties=dict(layer='roads')))
with fiona.open(db,layer='navigable') as f:
    for row in f:
        assert row.properties['scale']==1.5
        features.append(dict(geometry=mapping(shape(row.geometry).simplify(.014)),properties=dict(layer='navigable')))
x,y=np.loadtxt(z/'reclaimed.tsv',dtype=int).T
l,t=x.min(),y.min()
m=np.zeros((y.max()-t+1,x.max()-l+1),'u1')
m[y-t,x-l]=1
project=Affine(1/208,0,72+l/208,0,-1/240,50-t/240)
with fiona.open(db,'w',driver='GPKG',layer='canal_base_land',crs='EPSG:4326',schema=dict(geometry='Polygon',properties={'state':'str'})) as layer:
    for geom,_ in shapes(m,mask=m.astype(bool),transform=project):
        layer.write(dict(geometry=geom,properties={'state':'dry before opening'}))
with sqlite3.connect(db) as c:
    c.execute("update gpkg_contents set last_change='2026-12-24T00:00:00.000Z' where table_name in ('roads','canal_base_land')")
    assert c.execute('pragma integrity_check').fetchone()==('ok',)
    assert c.execute('select count(*) from roads').fetchone()==(569,)
    print('current road records',len(changed),'of 569, 1.5x navigable rivers',len(features)-569,'corrected dry cells',len(x))
shutil.copyfile(db,out/'world.gpkg')
shutil.copyfile('game/assets/map-426/expanded.webp',out/'expanded.webp')
(out/'core.json').write_text(json.dumps(dict(features=features),separators=(',',':')))
page=out/'index.html'
page.write_text(page.read_text().replace('歷史地理圖　5.10','歷史地理圖　5.11').replace('資料與製圖說明</a>','資料與製圖說明</a>　<a href="events.html#60">史事畫卷</a>' if 'events.html' not in page.read_text() else '資料與製圖說明</a>'))
notes=out/'sources.html'
text=notes.read_text().replace('Map 5.10','Map 5.11')
if 'canal_base_land' not in text:
    text+="""
<h2>5.11　津渡與道路</h2>
<p>三幅核心圖已校正預留渠口。GeoPackage 的 canal_base_land 紀錄渠道開鑿前補回的陸格。遊戲按事件另行顯示運河。道路保留水上段及原始端點，更新 256 條陸路及其長度與沿線坡度。這是路網製圖調整，沒有新增歷史津口。</p>
<p>下圖左為 5.10，右為 5.11。點圖可放大。</p>
<figure><a href="runan-review.png"><img width="696" style="max-width:100%" src="runan-review.png" alt="汝南兩處津口修改前後"></a><figcaption>汝南北側的兩段津渡</figcaption></figure>
<figure><a href="fengyi-review.png"><img width="1350" style="max-width:100%" src="fengyi-review.png" alt="馮翊沿岸道路修改前後"></a><figcaption>馮翊南岸共用陸路、內河港比例</figcaption></figure>
"""
notes.write_text(text)

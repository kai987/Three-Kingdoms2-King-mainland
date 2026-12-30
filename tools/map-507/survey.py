"""Dated display proposal. The campaign and its route graph are read-only."""
import csv,json
import numpy as np
from rasterio.features import shapes,rasterize
from rasterio.transform import from_bounds
from rasterio.warp import transform_geom
from shapely.geometry import Point,Polygon,shape,mapping
from shapely.ops import unary_union
from terrain import W,H,out,base
from catalog import sources,north,west
from remake.world_campaign import OWNERS,SITES

gaz=json.loads(open('tools/map-507/gazetteer.json').read())
dates=json.loads(open('game/map-gis-data.js').read().split('GameGISData=')[1].strip()[:-1])['dates']
sites=dates['20810']['sites']
# Deduplicate original positions across dates before checking each planning zone.
original={(k,x,y) for opening in dates.values() for k,((x,y),*_) in opening['sites'].items()}
locations=[(k,Point(72+x/26,50-y/30)) for k,x,y in sorted(original)]
dry=np.fromfile(base/'dry.bin','u1').reshape(H,W)
dem=np.fromfile(base/'height.bin','<i2').reshape(H,W)
features=[]
def point(key,area,name,pos,role,desc,source):
    refs={source:sources[source]}
    if isinstance(pos,int):
        label,x,y,quality,uri=gaz[str(pos)]
        refs['Pleiades · '+label]=uri
        grade='古址近似' if quality=='rough' or pos in (59993,59885) else '古址參考'
    elif isinstance(pos,str):
        (tx,ty)=sites[pos][0]
        x,y=round(72+tx/26,6),round(50-ty/30,6)
        grade='原圖位置'
    else:
        x,y=pos
        grade='設計推定'
    x,y=round(x,6),round(y,6)
    u,v=round((x-60)*26,5),round((60-y)*30,5)
    assert 0<u<2184 and 0<v<2100 and abs(60+u/26-x)<1e-6 and abs(60-v/30-y)<1e-6
    if isinstance(pos,str):assert np.allclose([u-312,v-300],sites[pos][0],atol=.0001,rtol=0)
    i,j=int(u*2),int(v*2)
    assert dry[j,i],(key,name,'water')
    data=dict(id=key,area=area,name=name,role=role,loc=grade,note=desc,x=u,y=v,height=int(dem[j,i]),old=x>=72 and y<=50,refs=refs)
    features.append(dict(type='Feature',geometry=dict(type='Point',coordinates=[x,y]),properties=data))
for key,name,pos,role,desc,ref in north:point(key,'north',name,pos,role,desc,ref)
for pid,name,role,desc,ref in west:point(str(pid),'west',name,pid,role,desc,ref)
for key in ['taxila','mathura','saketa','kausambi','pataliputra','campa']:
    core=key in ('taxila','mathura')
    assert OWNERS[key]=='realm_taxila'
    point(key,'west',SITES[key][0],key,'原圖城池','沿用遊戲城位。'+('屬犍陀羅或秣菟羅核心區。' if core else '拉巴塔克銘文涉及的東方城市。遊戲歸屬沿用劇本推定，銘文不足以證明 208 年仍屬直轄。'),'大都會博物館' if core else '拉巴塔克銘文')
assert {k for k in OWNERS if OWNERS[k]=='realm_taxila'}=={f['properties']['id'] for f in features if f['properties']['role']=='原圖城池'}
assert {k for k in OWNERS if OWNERS[k]=='realm_danhan'}=={'danhan','east_xianbei'}
# Hand-set outer planning envelopes. These do not encode claims of sovereignty.
# Broad corridors end before the settled commanderies. High mountain and lake
# pixels cannot contribute to pasture capacity. The published area is for the
# exported geometry, not a count of habitable people or taxable cropland.
bounds={
 'budu':[(106.4,41.8),(111,41.1),(113.6,41.2),(113.35,43.75),(110.6,44.7),(106.9,43.8)],
 'kebi':[(113.6,41.2),(116.1,41.05),(117.6,42.55),(117.2,45.4),(113.35,43.75)],
 'suli':[(117.6,42.55),(120.8,41.85),(123.6,43.5),(123.9,45.6),(119.3,46.7),(117.2,45.4)],
 'selenga':[(100.7,50.4),(104.7,49.55),(108.7,49.85),(112.7,51.5),(110.6,53.5),(105,52.9),(101.5,52.25)],
 'orkhon':[(97.6,46.3),(101.6,45.45),(104.8,46.85),(104.7,49.55),(100.7,50.4),(98.3,48.75)],
 'tuul':[(104.8,46.85),(106.1,45.7),(109.2,46.6),(108.7,49.85),(104.7,49.55)],
 'kerulen':[(109.2,46.6),(113.3,45.5),(117.1,46.5),(116.3,48.85),(112.8,49.7),(108.7,49.85)],
 'khovd':[(88.5,47.6),(92.1,45.8),(95.6,47.55),(95.1,49.7),(91.8,50.55),(88.1,49.7)]}
byid={f['properties']['id']:f for f in features}
assert len(byid)==len(features)==38
zones=[]
for key,rim in bounds.items():
    # Sample at 1/13 by 1/15 degree in the drawing projection.
    affine=from_bounds(60,-10,144,60,W//4,H//4)
    cell=rasterize([(Polygon(rim),1)],out_shape=(H//4,W//4),transform=affine,dtype='uint8')
    cell&=dry[2::4,2::4]&(dem[2::4,2::4]<2400)
    land=unary_union([shape(g) for g,k in shapes(cell,mask=cell>0,transform=affine) if k])
    poly=land.intersection(Polygon(rim)).buffer(0)
    assert poly.is_valid and poly.contains(shape(byid[key]['geometry'])),key
    assert all(poly.intersection(shape(z['geometry'])).area<1e-6 for z in zones)
    contained={k for k,pt in locations if poly.covers(pt)}
    assert contained=={'budu':{'danhan'},'suli':{'east_xianbei'}}.get(key,set()),(key,contained)
    geo=mapping(poly)
    area=round(shape(transform_geom('EPSG:4326','EPSG:6933',geo)).area/1e6)
    props=byid[key]['properties']
    props['km2']=area
    zones.append(dict(type='Feature',properties=dict(id=key,name=props['name'],km2=area,usage='遊戲牧區方案，非實測疆界'),geometry=geo))
    print(key,area,'km2')
for name,rows in [('places',features),('ranges',zones)]:
    (out/(name+'.geojson')).write_text(json.dumps(dict(type='FeatureCollection',features=rows),ensure_ascii=False,separators=(',',':'))+'\n')
with (out/'places.csv').open('w',encoding='utf-8-sig') as f:
    wr=csv.writer(f,lineterminator='\n')
    wr.writerow(['識別','分區','名稱','建議類別','坐標依據','東經','北緯','新X','新Y','高程概估m','原圖內','草場方案km²','說明','史料及坐標來源'])
    for r in features:
        p=r['properties']
        wr.writerow([p['id'],p['area'],p['name'],p['role'],p['loc'],*r['geometry']['coordinates'],p['x'],p['y'],p['height'],int(p['old']),p.get('km2',''),p['note'],' | '.join(p['refs'].values())])
print(len(features),'points',sum(not f['properties']['old'] for f in features),'outside original',len(zones),'ranges')
print(len(dates),'scenario dates,',len(locations),'distinct historical game positions, no unexpected towns in grazing areas')

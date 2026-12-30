"""Trace each actual drawing stroke and measure contacts and drainage changes."""
from collections import Counter
from pathlib import Path
import sys, json, hashlib, zlib, itertools
import numpy as np
import shapefile, shapely as s
from scipy.ndimage import minimum_filter
import build_geography as g
from geographic_grid import inverse, forward, vectors, SOURCE
from geographic_routes import stroke, resample
from build_extent import BOUNDS, project

cache = Path('build/m34')
assert hashlib.sha256((cache/'as.zip').read_bytes()).hexdigest()=='5f2a9c384829b59a22b2857c79bc294602aaa29c8794abd1e7bd7cf01057cc4a'
for name,digest in [('au','0d92e803d5b18837c811d133be87ea1fc4a1b7362c974a694e423c9bbcb479b8'),
                    ('si','e18f7b66b25ef49d63a0698f57614045f55d4fb8533f636ab655b6405db02f6a')]:
    assert hashlib.sha256((cache/(name+'.zip')).read_bytes()).hexdigest()==digest
lines = {}
route_pass = {}
def add(name, points, width):
    key = name
    i = 0
    while key in lines:
        i += 1
        key = name+'#'+str(i)
    lines[key] = (points,width)

def trace(mask,p,w):
    frame = sys._getframe(1)
    loc = frame.f_locals
    if frame.f_code.co_name=='hydrography':
        if 'extras' in loc:
            key=loc['k']
        elif 'rivers' in loc:
            key=next((loc['names'].get(k,k) for k,v in loc['rivers'].items() if v is p),loc['k'])
        elif 'middle' in loc:
            key=next(k for k in ['upper','middle','lower'] if loc[k] is p)
        else:
            key=loc['name']
        add(key,p,w)
    elif frame.f_code.co_name=='build' and mask is loc['water']:
        # The last pass retraces the simplified shipping corridors.
        route_pass[loc['tag']]=(p,w)
    stroke(mask,p,w)
g.stroke=trace
raw,_=g.build(cache,False)
assert raw==json.loads((g.GAME/'map-geography.js').read_text().split('=',1)[1].strip(';\n '))
z=np.frombuffer(zlib.decompress((SOURCE/'geographic-metres.zlib').read_bytes()),'<u2').reshape(1024,1352)
floor=minimum_filter(z,7)
basins=[];ids=[]
for item in itertools.chain.from_iterable(shapefile.Reader(str(cache/f'hybas_{n}_lev06_v1c')).iterShapeRecords() for n in ['as','au','si']):
    basin=s.geometry.shape(item.shape.__geo_interface__)
    basins.append(basin)
    ids.append(int(item.record.MAIN_BAS))
tree=s.STRtree(basins)
def matches(xy):
    hits=np.zeros(len(xy),dtype=int)
    i,j=tree.query(s.points(xy),predicate='within')
    hits[i]=np.asarray(ids)[j]
    return {str(k):int(n) for k,n in Counter(hits.tolist()).most_common()}

def examine(rows,wide):
    geoms=[s.LineString(p) for p,_ in rows.values()]
    nearby=s.STRtree(geoms)
    names=list(rows)
    details={}
    for i,(key,(p,w)) in enumerate(rows.items()):
        xy=resample(p,1)
        loc=xy/[26,-30]+[72,50] if wide else np.stack(inverse(*xy.T),axis=-1)
        valid=((xy>=[0,0])&(xy<([1872,1800] if wide else [1352,1024]))).all(axis=1)
        if wide:
            base=forward(loc)
            valid &= ((base<0)|(base>=[1352,1024])).any(axis=1)
        if not valid.any():continue
        u,v=xy[valid].astype(int).T
        near=nearby.query(geoms[i],predicate='dwithin',distance=5)
        contacts={}
        for j in sorted(near):
            if i==j:continue
            dist=geoms[i].distance(geoms[j])
            if dist>(w+rows[names[j]][1])/2+.45:continue
            t=s.line_locate_point(geoms[i],s.get_point(s.shortest_line(geoms[i],geoms[j]),0),normalized=True)
            contacts[names[j]]=[round(t,3),round(dist,2)]
        entry={'width':w,'ends':loc[valid][[0,-1]].round(3).tolist(),'basins':matches(loc[valid]),'near':contacts}
        if not wide:
            level=floor[v,u].astype(int)
            entry['rise']=int(np.max(level-np.minimum.accumulate(level)))
        details[key]=entry
    return details

outer={}
for i,(name,p) in enumerate(vectors(cache,'rivers_lake_centerlines',False,BOUNDS)):
    if name and len(p)>=2:
        wide=project(p)
        outer[name+'#'+str(i)]=(wide,3 if name in {'Ile','Tarim','Indus','Ganges','Brahmaputra','Mekong','Amur','Kapuas'} else 1.4)
# Test both continuous lines and contacts introduced by rasterization.
def contacts(data,shape):
    masks={}
    for k,(p,w) in data.items():
        mask=np.zeros(shape,bool)
        stroke(mask,p,w)
        # Padding prevents a wraparound contact between different rows.
        masks[k]=set(np.flatnonzero(np.pad(mask,1)))
    out=[]
    for i,(k,pts) in enumerate(masks.items()):
        edge={p+dy*(shape[1]+2)+dx for p in pts for dy in (-1,0,1) for dx in (-1,0,1)}
        for n in list(masks)[i+1:]:
            if edge & masks[n]:
                out.append([k,n,len(pts & masks[n])])
    return out
def raster(rows):
    ink = np.zeros((512,676),bool)
    for p,w in rows.values():
        stroke(ink,p,w)
    return ink

extra = raster(route_pass)&~raster(lines)
print('navigation retrace',len(route_pass),'extra cells',int(extra.sum()))
np.savez_compressed(cache/(sys.argv[1]+'-beds.npz'),**{k:raster({k:v}) for k,v in lines.items()})
(cache/(sys.argv[1]+'-retrace.json')).write_text(json.dumps({
    'routes':len(route_pass),'extraCellsYX':np.argwhere(extra).tolist()
},indent=1)+'\n')
result={'core':examine(lines,False),'margin':examine(outer,True)}
result['touch']=contacts(lines,(512,676))
result['outertouch']=contacts({k:v for k,v in outer.items() if k in result['margin']},(900,936))
(cache/(sys.argv[1]+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=1)+'\n')
for group in ['core','margin']:
    report=result[group]
    print(group,len(report),'unmatched',sum(not any(int(k) for k in e['basins']) for e in report.values()))

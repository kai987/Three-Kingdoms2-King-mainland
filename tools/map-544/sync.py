"""Rebuild the local GIS road, section and crossing layers from the game survey."""
import json, math, sys, sqlite3, shutil
from collections import defaultdict
from pathlib import Path
import fiona
import numpy as np
from remake.travel import kilometers

out=Path('build/m503/public/map510')
root=Path('docs/verification/map-544')
db=root/'world.gpkg'
src=Path('docs/verification/map-512/world.gpkg')
work=Path('build/route-art')
base=work/'survey-before.js'
def survey(path):
    return json.loads(path.read_text().split('GameGISData=')[1].strip()[:-1])
old=survey(base)
g=survey(Path('game/map-gis-data.js'))
changes={i for i,(a,b) in enumerate(zip(old['roads'],g['roads'])) if a!=b}
assert len(changes)==11 and old['dates']==g['dates'] and old['ports']==g['ports']
assert old['paths']==g['paths']
def distinct(data):
    def key(ps):
        return tuple(sorted(tuple(round(x,5) for x in p) for p in (ps[0],ps[-1])))
    return {key(ps)for _,_,p,_ in data['roads'] for w,ps in p if w and math.dist(ps[0],ps[-1])>=1.1}|{key(ps)for _,ps,_ in data['ferries']}
print('ferry spans including named ones',len(distinct(old)),len(distinct(g)))
def coords(ps):
    return [(x/26+72,50-y/30)for j,(x,y)in enumerate(ps) if not j or ps[j]!=ps[j-1]]
def geo(pts):
    return dict(type='LineString',coordinates=coords(pts))
def rebuild(layer,rows):
    with fiona.open(src,layer=layer) as orig:
        with fiona.open(db,'w',driver='GPKG',layer=layer,crs='EPSG:4326',schema=orig.schema)as dst:
            dst.writerecords(rows(orig))
slope=np.memmap('build/m426/slope.raw','<u2','r',shape=(14400,14976))
def roads(f):
    for row in f:
        meta=dict(row.properties)
        i=int(meta['key'])
        a,b,p,_=g['roads'][i]
        assert (a,b)==(meta['src'],meta['dst'])
        line=geo([v for _,ps in p for v in ps])
        ll=line['coordinates']
        km=round(sum(kilometers(a,b)for a,b in zip(ll,ll[1:])),1)
        meta.update(km=km)
        if i in changes:
            xy=np.array([((x-72)*26,(50-y)*30)for x,y in ll])
            d=np.r_[0,np.linalg.norm(np.diff(xy,axis=0),axis=1).cumsum()]
            sample=np.linspace(0,d[-1],int(d[-1]*32)+2)
            x,y=[(np.interp(sample,d,v)*8).astype(int) for v in xy.T]
            meta.update(grade=round(float(slope[y,x].mean()/10),1),method='5.44')
        yield dict(geometry=line,properties=meta)

def sections(_):
    days=defaultdict(list)
    for day,e in g['dates'].items():
        for i in e['roads']: days[i].append(day)
    for i,(a,b,p,pier)in enumerate(g['roads']):
        for seq,(flag,ps)in enumerate(p+([(2,pier)] if pier else [])):
            yield dict(geometry=geo(ps),properties=dict(road=i,seq=seq,kind=['land','wet','pier'][flag],epochs=','.join(days[i])))
    for i,(_,span,links)in enumerate(g['ferries']):
        for j,ps in enumerate([span,*links]):
            yield dict(geometry=geo(ps),properties=dict(road=-1-i,seq=j,kind='land' if j else 'wet',epochs='all'))

def crossings(f):
    for row in f:
        meta=dict(row.properties)
        i=meta['road']
        if i not in changes or meta['status']!='津口':
            yield row
            continue
        j=int(meta['key'].split('-')[-1])
        line=[ps for wet,ps in g['roads'][i][2] if wet][j]
        a,b=coords([line[0],line[-1]])
        meta['banks']=json.dumps([[round(x,6)for x in p]for p in (a,b)])
        yield dict(properties=meta,geometry=dict(type='Point',coordinates=tuple((x+y)/2 for x,y in zip(a,b))))

shutil.copyfile(src,db)
for layer,writer in [('roads',roads),('road_sections',sections),('crossings',crossings)]:
    rebuild(layer,writer)
with sqlite3.connect(db) as c:
    c.execute("update gpkg_contents set last_change='2026-12-25T00:00:00.000Z' where table_name in ('roads','road_sections','crossings')")
    assert c.execute('pragma integrity_check').fetchone()==('ok',)
for layer,writer in [('roads',roads),('road_sections',sections),('crossings',crossings)]:
    with fiona.open(src,layer=layer)as orig,fiona.open(db,layer=layer)as updated:
        for row,expected in zip(updated,writer(orig),strict=True):
            assert dict(row.properties)==dict(expected['properties'])
            assert list(row.geometry.coordinates)==list(expected['geometry']['coordinates'])
        print(layer,len(updated))
sys.path.insert(0,'tools/map-512')
from sites import city_positions
n={'dates':{day:dict(roads=e['roads'],centres=[])for day,e in g['dates'].items()}}
for day,_,_,p,centre in city_positions(g):
    n['dates'][day]['centres'].append([p,centre])
out.mkdir(parents=True,exist_ok=True)
assert all(e['roads']==g['dates'][k]['roads'] for k,e in n['dates'].items())
n.update({k:g[k]for k in ['roads','ports','ferries']})
for name in ('world.gpkg','network.json'):
    tmp=out/(name+'.tmp')
    if name.endswith('json'):tmp.write_text(json.dumps(n,ensure_ascii=False,separators=(',',':')))
    else:shutil.copyfile(db,tmp)
    tmp.replace(out/name)
print('updated',out)

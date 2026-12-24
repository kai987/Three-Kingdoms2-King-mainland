"""Check the delivered bytes against the game, including all activation dates."""
import csv
import gzip
import json
from pathlib import Path
import sqlite3
import sys
import numpy as np
import rasterio
from shapely.geometry import shape
from build import digest, game, old, wet, art, national, world, survey

out=Path(sys.argv[1])
def load(p):
    return json.loads(p.read_bytes())

info=load(out/'survey.json')
assert info['game']==digest(game) and info['water']==digest(survey/'water.raw')
assert info['overview']==digest(Path('game/assets/map-426/world.webp'))
assert info['ratio']==1.5
assert game.read_bytes()==(survey/game.name).read_bytes()
data=json.loads(game.read_text().split('GameGISData=')[1].strip()[:-1])
d=load(out/'world.json')
assert len(d['tiles'])==48
grid=np.where(old==2,2,wet)
count=0
for name,box in [('world',[0,0,1872,1800]),('overview',[312,0,1248,1200])]+[(k,t['bounds']) for k,t in d['tiles'].items()]:
    x,y,w,h=[v*8 for v in box]
    a=grid[y:y+h,x:x+w]
    if name in ['world','overview']:
        a=a[4::8,4::8]
    else:
        count+=a.size
    with gzip.open(out/(name+'.bin'),'rb') as f:
        raw=f.read()
    assert len(raw)==9*a.size and raw[-a.size:]==a.tobytes(),name
assert count==wet.size
with rasterio.open(out/'national.tif') as src, rasterio.open('build/m423/public/national.tif') as ref:
    assert src.transform==ref.transform and src.crs==ref.crs
    for i in range(1,6):
        assert src.checksum(i)==ref.checksum(i)
    assert np.array_equal(src.read(6),grid[:9600,2496:12480])
    delta=np.zeros_like(grid)
    delta[:9600,2496:12480]=(src.read(6)==1)&(ref.read(6)!=1)
    for name,box in [('world',[0,0,1872,1800]),('overview',[312,0,1248,1200])]+[(k,t['bounds']) for k,t in d['tiles'].items()]:
        x,y,w,h=[v*8 for v in box]
        arr=delta[y:y+h,x:x+w]
        if name in ['world','overview']:
            arr=arr[4::8,4::8]
        file=out/('added-'+name+'.bin')
        assert bool(arr.any())==file.exists()
        if file.exists():
            assert gzip.decompress(file.read_bytes())==np.packbits(arr).tobytes()
print('48 sheets,',count,'cells, both overviews, event canal, added water and national GeoTIFF: exact')

water=load(out/'water208.json')
assert water['survey']==info
hist={r['id']:r for r in load(national/'water208.json')['items']}
features={r['properties']['id']:r['properties'] for r in load(out/'water208.geojson')['features']}
faces={(a['properties']['river'],a['properties']['scale']):a['geometry'] for a in load(out/'banks.geojson')['features']}
design={a['properties']['id']:a['geometry'] for a in load(art/'banks500.geojson')['features']}
assert len(design)==32 and len(faces)==64
with sqlite3.connect(out/'water208.gpkg') as db:
    table={k:(m,json.loads(rows)) for k,m,rows in db.execute('select id,scale,widths from river where scale>1')}
    assert len(table)==32
for r in water['items']:
    k=r['id']
    if k not in design:
        assert r==hist[k]
        continue
    oldrow=hist[k]
    assert r['p']==oldrow['p']
    assert r['profile']==([1,1.3,1.6] if k=='luan' else oldrow['profile'])
    assert r['multiplier']==features[k]['scale']==table[k][0]==1.5
    assert table[k][1]==r['widths']==json.loads(features[k]['widths'])
    if k!='luan':
        assert r['faces']['1']==oldrow['faces']['1']
    else:
        assert r['faces']['1']==faces[k,1]['coordinates']
        assert faces[k,1]==load(art/'luan-base.json')['geometry']
    assert r['faces']['1.5']==design[k]['coordinates']
    assert design[k]==faces[k,1.5] and shape(design[k]).is_valid
    for v,b in zip(r['widths'],oldrow['widths'],strict=True):
        assert v['modern_m']==b['modern_m'] and abs(v['relative']-v['base']*1.5)<1e-6
with open(art.parent/'widths.tsv') as f:
    rows=list(csv.DictReader(f,delimiter='\t'))
    assert len(rows)==1952
    for row in rows:
        profile=d['channels'][row['id']]['profile']
        base=np.interp(int(row['step/60']),[0,30,60],profile)
        assert abs(base*1.5-float(row['design']))<1e-6
print('32 original axes, 64 bank polygons, 1952 tapered widths, modern reference values and 1.5x scale checked')

for key,folder in [('national',national),('world',world)]:
    prior=load(folder/(key+'.json'))
    doc=load(out/(key+'.json'))
    assert doc['survey']==info
    for field in ['towns','ports','voyages','paths','canals','aliases','unpaired','unassigned']:
        assert doc[field]==prior[field],field
    for k,c in doc['channels'].items():
        assert c['multiplier']==1.5
        assert np.all(np.diff(c['profile'])>0)
        assert [v['width'] for v in c['parts']]==[round(b*1.5,7) for b in c['profile']]
    spans=events=0
    for i,road in enumerate(doc['roads']):
        base=prior['roads'][i]
        if road['id']=='hanzhong:jingzhao:ziwu':
            assert data['roads'][i][2]==[[0,road['p']]] and not road['cross']
            assert road['km']<base['km'] and road['priorControls']==base['priorControls']
        else:
            assert road['p']==base['p']
        assert [c for c in road['cross'] if c.get('event')]==[c for c in base['cross'] if c.get('event')]
        actual=[c['track'] for c in road['cross'] if not c.get('event')]
        assert actual==[p for flag,p in data['roads'][i][2] if flag]
        spans+=len(actual)
        events+=len(road['cross'])-len(actual)
        for j,c in enumerate(road['cross']):
            if 'ford' in c:
                f=doc['fords'][c['ford']]
                assert [i,j] in f['members'] and c['track'] in (f['track'],f['track'][::-1])
    for k,p,links in data['ferries']:
        record=doc['studies'][k]
        assert record['track424']==p and record['ends']==[p[0],p[-1]]
        assert links==[v['points'] for v in record['links']]
        assert [v[0] for v in links]==record['ends']
    for e in doc['epochs']:
        current=data['dates'][str(e['date'])]
        for k,c in e['active'].items():
            assert [c['xy'],c['seat']]==current['sites'][k][:2]
        if key=='world':
            assert e['roads']==current['roads'] and e['routes']==current['routes']
        assert set(e['fords']+e['reservedFords'])=={c['ford'] for i in e['roads'] for c in doc['roads'][i]['cross'] if 'ford' in c}
    with sqlite3.connect(out/(key+'.gpkg')) as db:
        assert db.execute('select count(*) from navigable where scale=1.5 and abs(width-1.5*base)<0.000001').fetchone()==(96,)
        assert db.execute('select count(*) from crossings').fetchone()==(spans+events,)
        assert db.execute('select count(*) from landings').fetchone()==(2*len(doc['fords']),)
    print(key,len(doc['epochs']),'epochs',len(doc['roads']),'roads',spans,'wet spans',events,'event crossings, 3 ferries, 6 approaches, 96 GPKG widths')
assert len(d['roads'])==len(data['roads'])==569
assert d['voyages']==data['voyages'] and set(d['ports'])==set(data['ports'])
assert all([v['bank'],v['position'],v['modes']]==data['ports'][k] for k,v in d['ports'].items())
assert set(d['paths'])==set(data['paths'])
for k,v in d['paths'].items():
    mode,p,event=data['paths'][k]
    assert mode==v['kind'] and v.get('event')==event and np.allclose(v['p'],p,atol=2e-6,rtol=0)
print('145 ports, 324 voyages, 328 paths verified against game coordinates')

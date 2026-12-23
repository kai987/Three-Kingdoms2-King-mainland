"""Independent read-back of both interchange formats and baseline registration."""
import hashlib,json,sqlite3,math
from pathlib import Path
from collections import Counter
import fiona
from shapely.geometry import shape,box
from urllib.parse import urlparse

out=Path('build/m411/public')
base=Path('build/m410/public')
doc=Path('docs/verification')
survey=json.loads((doc/'map-d22/survey.json').read_text())
for line in (doc/'map-410/outputs.sha256').read_text().splitlines():
    digest,path=line.split()
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
network=json.loads((base/'network.json').read_text())
for k in ['roads','bridges']:
    assert network[k]==survey[k]
dataset=json.loads((out/'catalog.json').read_text())
refs=dataset['sources']
assert all(urlparse(s['url']).scheme=='https' and s['note'] and s['date'] for s in refs.values())
rows={r['id']:r for r in dataset['records']}
assert len(rows)==35 and Counter(r['group'] for r in rows.values())==dict(port=15,ferry=4,river=11,coast=5)
og={t['id']:t['p'] for t in survey['ports'] if 1092<=t['p'][0]<1248 and 300<=t['p'][1]<450}
chart=(base.parent/'banks.raw').read_bytes()
geos=json.loads((out/'history.geojson').read_text())['features']
bykey={(f['properties']['id'],f['properties']['role']):f for f in geos}
assert len(bykey)==len(geos)==99
db=out/'d22-208.gpkg'
with sqlite3.connect('file:'+str(db)+'?mode=ro',uri=True) as c:
    assert c.execute('pragma integrity_check').fetchone()==('ok',)
    assert not c.execute('pragma foreign_key_check').fetchall()
    assert dict(c.execute('SELECT code,url FROM sources'))=={k:v['url'] for k,v in refs.items()}
    assert dict(c.execute('SELECT id,title FROM studies'))=={k:v['title'] for k,v in rows.items()}
    links=set(c.execute('SELECT study,source FROM citations'))
    assert links=={(k,s) for k,r in rows.items() for s in r['refs']}
    routes=set(c.execute('SELECT study,route FROM route_links'))
    expected=set()
    for line in (doc/'map-326/routes.tsv').read_text().splitlines()[1:]:
        route,p,q,*_=line.split('\t')
        for k,r in rows.items():
            if r.get('original') in [p,q]:
                expected.add((k,route))
    assert routes==expected
    print(len(rows),'studies',len(refs),'sources',len(links),'citations',len(routes),'route links')
seen=set()
for layer in ['sites','courses','search_areas']:
    with fiona.open(db,layer=layer) as f:
        assert f.crs.to_epsg()==4326
        for entry in f:
            p=entry.properties
            pair=p['id'],p['role']
            g=shape(entry.geometry)
            assert pair not in seen and g.is_valid and not g.is_empty and box(114,35,120,40).covers(g)
            assert g.equals_exact(shape(bykey[pair]['geometry']),1e-10)
            assert p['title']==rows[p['id']]['title']
            assert p['refs'].split()==rows[p['id']]['refs']
            seen.add(pair)
assert seen==set(bykey)
print('GeoPackage / GeoJSON',len(seen),'features identical, EPSG:4326, geometry and bounds OK')
errors=[]
def point(g):
    x,y=g.coords[0]
    return (x-72)*26,(50-y)*30
def wet(g):
    x,y=point(g)
    return bool(chart[int((y-300)*8)*1248+int((x-1092)*8)])
for k,r in rows.items():
    p=shape(bykey[k,'proposal']['geometry'])
    zone=shape(bykey[k,'search']['geometry'])
    assert zone.buffer(1e-9).covers(p)
    assert r['evidence'] in ('高','中','低') and r['location'] in ('中','低')
    assert r['reason'] and r['caveat'] and r['refs']
    if r['group'] in ['port','ferry']:
        assert wet(p)==r['wet']
        if r['group']=='port':
            old=shape(bykey[k,'original']['geometry'])
            assert wet(old)
            errors.append(math.dist(point(old),og.pop(r['original'])))
            assert (r['shift']==0)==old.equals(p)
        else:
            assert (k,'original') not in bykey
        assert zone.intersects(shape(bykey[r['parent'],'proposal']['geometry']))
assert not og and len(errors)==15 and max(errors)<.001
print('15 baselines, max EQC discrepancy',max(errors),'fixed towns',len(network['towns']))
print('No original line or ferry record:',[k for k in rows if (k,'original') not in bykey])
print('Proposed centres on current land:',[k for k,r in rows.items() if r.get('wet') is False])
print('Port shifts (km)',{k:r['shift'] for k,r in rows.items() if r.get('shift')})

"""Bundle the two survey sheets with linked references for desktop GIS."""
from pathlib import Path
import json,sqlite3
import fiona

out=Path('build/m415/public')
db=out/'survey-208.gpkg'
db.unlink(missing_ok=True)
features=[]
sources={}
studies=[]
links=[]
for k in ['han','d22']:
    d=json.loads((out/(k+'.json')).read_text())
    fc=json.loads((out/(k+'.geojson')).read_text())
    sources.update(d['sources'])
    features.extend(fc['features'])
    for row in d['sites']:
        studies.append((row['id'],k,208,row['title'],row['kind'],row['km'],row['evidence'],row['location'],
                        row['reason'],row['caveat'],row['action']))
        links.extend((row['id'],c) for c in row['refs'])
fields={k:'str' for k in ['id','name','kind','phase','evidence','location','refs','decision','town','type','navigable_208']}
fields['km']='float'
with fiona.Env(OGR_CURRENT_DATE='2000-01-01T00:00:00.000Z'):
    for ty,layer in [('Point','sites'),('LineString','lines')]:
        with fiona.open(db,'w',driver='GPKG',layer=layer,crs='EPSG:4326',
                        schema={'geometry':ty,'properties':fields}) as target:
            for f in features:
                if f['geometry']['type']==ty:
                    target.write(dict(geometry=f['geometry'],properties={k:f['properties'].get(k) for k in fields}))
with sqlite3.connect(db) as c:
    c.executescript("""
        CREATE TABLE studies(id TEXT PRIMARY KEY,zone TEXT,epoch INTEGER,title TEXT,category TEXT,
          radius_km REAL,evidence TEXT,location TEXT,reason TEXT,caveat TEXT,decision TEXT);
        CREATE TABLE sources(code TEXT PRIMARY KEY,title TEXT,era TEXT,url TEXT,note TEXT);
        CREATE TABLE citations(study TEXT REFERENCES studies(id),source TEXT REFERENCES sources(code),
          PRIMARY KEY(study,source));
    """)
    c.executemany('INSERT INTO studies VALUES(?,?,?,?,?,?,?,?,?,?,?)',studies)
    c.executemany('INSERT INTO sources VALUES(?,?,?,?,?)',[(k,s['title'],s['date'],s['url'],s['note']) for k,s in sources.items()])
    c.executemany('INSERT INTO citations VALUES(?,?)',links)
    for t in ['studies','sources','citations']:
        c.execute("INSERT INTO gpkg_contents(table_name,data_type,identifier) VALUES(?,'attributes',?)",(t,t))
    c.execute("UPDATE gpkg_contents SET last_change='2000-01-01T00:00:00.000Z'")
print(len(studies),'studies',len(sources),'sources',len(links),'citations',len(features),'geometries')

"""Assemble the independent dated GIS survey before compiling the client."""
import hashlib,shutil,csv
import fiona
from rasterio.features import shapes,rasterize
from rasterio.transform import Affine
import shapely
from shapely.geometry import shape as geometry,mapping
from common import *

transform=Affine(1/13,0,60,0,-1/15,60)
dest=build/'world.gpkg'
def add(layer,kind,rows):
    schema={k:{int:'int',str:'str',float:'float'}[type(v)]for k,v in rows[0]['properties'].items()}
    with fiona.open(dest,'w',driver='GPKG',layer=layer,crs='EPSG:4326',schema=dict(geometry=kind,properties=schema)) as f:
        f.writerecords(rows)

def write():
    shutil.copyfile(database,dest)
    previous=Path('docs/verification/map-514/world.gpkg')
    for layer in fiona.listlayers(previous):
        if not layer.startswith('playable_'):continue
        with fiona.open(previous,layer=layer) as src, fiona.open(dest,'w',driver='GPKG',layer=layer,
             crs='EPSG:4326',schema=src.schema) as dst:dst.writerecords(src)
    chart,rim=baseline()
    old=unpack(chart['districts'],(900,936))
    geo=json.loads((build/'terrain-districts.geojson').read_text())['features']
    new=rasterize([(f['geometry'],i) for i,f in enumerate(geo,1)],out_shape=old.shape,transform=Affine(1/13,0,72,0,-1/15,50))
    assert np.array_equal(new,np.fromfile(build/'expected.bin','u1').reshape(old.shape))
    outer=unpack(rim['runs'])
    changes=(old!=new)&(outer[board]==0)
    assert not (changes&(terrain()==0)).any()
    add('frontier_survey','MultiPolygon',geo)
    counties=json.loads((build/'divisions.geojson').read_text())['features']
    for f in counties:
        for k in ('donors','epochs'):
            f['properties'][k]=','.join(map(str,f['properties'][k]))
    add('historic_counties','MultiPolygon',counties)
    land=np.pad(terrain()>0,((150,0),(156,0)))
    def holes(g):
        return nd.binary_fill_holes(g>0)&(g==0)&land
    editions=[];catalog=[];seen={}
    for t in openings():
        key=t['key'];n=t['count']
        sites=t['sites']
        g=loadgrid(build/('core'+key+'.bin'))
        names=['']+[s['id']for s in sites]
        remap=np.array([0]+[names.index(k) for k in chart['districts']],dtype='u2')
        assert not ((g[board]>0)&(g[board]<=n)&changes).any()
        g[board][changes]=remap[new[changes]]
        previous_grid=loadgrid(build/'before'/(key+'.bin'))
        assert not (holes(g)&~holes(previous_grid)).any(),t['epoch']
        assert not ((g>0)&(previous_grid==0)&~land).any()
        g.tofile(build/('gis'+key+'.bin'))
        for i,s in enumerate(sites,1):
            assert g[pin(s)]==i,(key,s['id'])
        # Deduplicate identical GIS geometries, retaining all 6,310 links to the openings.
        windows=nd.find_objects(g)
        for i,s in enumerate(sites,1):
            win=windows[i-1]
            y,x=win[0].start,win[1].start
            mask=(g[win]==i)
            token=(s['id'],y,x,mask.shape,hashlib.sha256(mask.tobytes()).digest())
            if token not in seen:
                parts=[]
                for o,v in shapes(mask.astype('u1'),mask=mask,transform=transform*Affine.translation(x,y)):
                    obj=shapely.set_precision(shapely.make_valid(geometry(o)),1e-7)
                    parts.extend(p for p in shapely.get_parts(obj) if p.geom_type=='Polygon')
                poly=shapely.MultiPolygon(parts)
                assert poly.is_valid and abs(poly.area*195-mask.sum())<.002,(s['id'],poly.area*195,mask.sum())
                seen[token]=len(editions)+1
                editions.append(dict(geometry=mapping(poly),properties=dict(id=s['id'],name=s['name'],
                    revision=seen[token],cells=int(mask.sum()),basis='地形推定' if i>n else '跨期郡界採樣及分期推定')))
            catalog.append((t['epoch'],i,s['id'],seen[token],s['x'],s['y']))
    add('district_shapes','MultiPolygon',editions)
    red=[editions[r[3]-1] for r in catalog if r[0]==20810]
    add('districts_208','MultiPolygon',red)
    with sqlite3.connect(dest) as db:
        db.execute('CREATE TABLE district_index (fid INTEGER PRIMARY KEY,epoch INTEGER,code INTEGER,site TEXT,revision INTEGER,x REAL,y REAL,UNIQUE(epoch,site))')
        db.executemany('INSERT INTO district_index(epoch,code,site,revision,x,y) VALUES(?,?,?,?,?,?)',catalog)
        db.execute("INSERT INTO gpkg_contents(table_name,data_type,identifier) VALUES('district_index','attributes','district_index')")
        db.execute("UPDATE gpkg_contents SET last_change='2000-01-01T00:00:00.000Z'")
        assert db.execute("pragma integrity_check").fetchone()==('ok',)
        assert not db.execute("pragma foreign_key_check").fetchall()
        assert len(catalog)==6310 and len(red)==210
    print('layers',len(fiona.listlayers(dest)),'shapes',len(editions),'dated records',len(catalog))
    # Decode back from the delivered database, including duplicate coverage checks.
    with fiona.open(dest,layer='district_shapes') as src:
        polys={f.properties['revision']:geometry(f.geometry) for f in src}
    for t in openings():
        pairs=[(polys[r[3]],r[1]) for r in catalog if r[0]==t['epoch']]
        grid=rasterize(pairs,out_shape=shape,transform=transform)
        assert np.array_equal(grid,loadgrid(build/('gis'+t['key']+'.bin')))
        assert abs(sum(p.area for p,i in pairs)*195-np.count_nonzero(grid))<.04
    print('30 GIS grids round-trip, 0 missing cells, 0 double assignments')
    shutil.copyfile(dest,out/'world.gpkg')
if __name__=='__main__':write()

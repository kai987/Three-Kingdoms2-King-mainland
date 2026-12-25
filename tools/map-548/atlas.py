"""Write the 5.48 vector and raster GIS from the same fields used for painting."""
import csv, json, shutil, sqlite3
import fiona, shapely as sh, numpy as np, rasterio
from rasterio.transform import from_bounds
from shapely.geometry import shape,mapping,LineString
from rivers import db,z,out,size,extent,channels

world=out/'world.gpkg'
profiles=json.loads((z/'profiles.json').read_text())
eco={int(r['eco_id']):r for r in csv.DictReader((out/'ecoregions.tsv').open(),delimiter='\t')}
shore=np.memmap(z/'shore.raw','<i2','r',shape=size)

def raster(name,data,options):
    h,w=data.shape
    with rasterio.open(out/name,'w',driver='GTiff',width=w,height=h,count=1,
                       transform=from_bounds(*extent.bounds,w,h),crs='EPSG:4326',dtype=data.dtype,
                       tiled=True,compress='deflate',**options) as dst:
        dst.write(data,1)
        dst.update_tags(MAP_VERSION='5.48',description='1=water, 0=land' if name=='water.tif' else 'RESOLVE 2017 ECO_ID, 0=no data')
    with rasterio.open(out/name) as src:
        for _,window in src.block_windows(1):
            assert np.array_equal(src.read(1,window=window),data[window.toslices()])
        assert tuple(src.bounds)==extent.bounds

def layer(name,schema,rows):
    with fiona.open(world,'w',driver='GPKG',layer=name,crs='EPSG:4326',schema=schema) as dst:
        dst.writerecords(rows)
    with fiona.open(world,layer=name) as src:
        print(name,len(src))
        assert all(sh.is_valid(shape(r.geometry)) for r in src)

def channel_rows():
    originals=(line for _,_,line in channels() if LineString(sh.get_coordinates(line)*[26,30]).length>=.1)
    for fid,((source,name,mode,pts,values,hits),line) in enumerate(zip(profiles,originals,strict=True),1):
        # A sub-station braid may loop back to its starting point. Keep its
        # actual intermediate vertices rather than a zero-length feature.
        if LineString(pts).length==0:
            assert len(set(values))<=1
            pts=list(line.coords)
            values=values[:1]*len(pts)
        w=np.array(values)/32
        v=w[w>0]
        meta=dict(segment=fid,source=source,river=name,mode=mode,stations=len(pts),matched=hits,
                  applied=len(v),first=float(v[0]) if len(v) else None,last=float(v[-1]) if len(v) else None,
                  width32=json.dumps(values,separators=(',',':')))
        yield dict(geometry=mapping(LineString(pts)),properties=meta)

def regions():
    with fiona.open('build/m506/eco/Ecoregions2017.shp') as src:
        for r in src.filter(bbox=extent.bounds):
            k=r.properties['ECO_ID']
            if k not in eco:continue
            g=shape(r.geometry).intersection(extent).simplify(.006,preserve_topology=True)
            g=sh.MultiPolygon([p for p in sh.get_parts(sh.make_valid(g)) if p.geom_type=='Polygon'])
            if g.is_empty:continue
            row=eco[k]
            yield dict(geometry=mapping(g),properties=dict(eco_id=k,name=row['region'],cover=row['cover'],biome=int(row['biome'])))

def margin(src):
    field=np.memmap(z/'seeds.raw','u1','r',shape=size)
    for r in src:
        p=dict(r.properties)
        p.update(previous=p['width'],width_basis='not channel')
        if p['layer']=='rivers_lake_centerlines':
            xy=sh.get_coordinates(sh.segmentize(shape(r.geometry),.012))
            x,y=np.floor((xy-[60,60])*[208,-240]).astype(int).T
            w=np.zeros(len(x))
            for j in range(-3,4):
                for i in range(-3,4):
                    w=np.maximum(w,field[(y+j).clip(0,size[0]-1),(x+i).clip(0,size[1]-1)])
            v=w[w>0]
            if len(v):
                p.update(width=float(np.median(v)/32),width_basis='profile median')
            else:p.update(width_basis='survey retained')
        yield dict(geometry=r.geometry,properties=p)

shutil.copyfile(db,world)
raster('water.tif',(shore>0).astype('u1'),dict(nbits=1))
raster('ecoregions.tif',np.fromfile(z/'eco.raw','u2').reshape(2100,2184),dict(nodata=0))
layer('channel_profiles',dict(geometry='LineString',properties=dict(segment='int',source='str',river='str',
    mode='str',stations='int',matched='int',applied='int',first='float',last='float',width32='str')),channel_rows())
layer('vegetation',dict(geometry='MultiPolygon',properties=dict(eco_id='int',name='str',cover='str',biome='int')),regions())
layer('tidal_reaches',dict(geometry='LineString',properties=dict(hydro_id='int',river='str',width='float',basis='str')),
      json.loads((z/'outlets.json').read_text()))
with fiona.open(db,layer='rim_hydro') as f:
    schema=f.schema
    schema['properties'].update(previous='float',width_basis='str')
    layer('rim_hydro',schema,margin(f))
with sqlite3.connect(world) as conn:
    conn.execute("update gpkg_contents set last_change='2026-12-25T00:00:00.000Z' where table_name in ('vegetation','channel_profiles','rim_hydro')")
    assert conn.execute('pragma integrity_check').fetchone()==('ok',)
    assert not conn.execute('pragma foreign_key_check').fetchall()
    conn.execute('attach database ? as baseline',(str(db),))
    for table in ['district_index','district_shapes','seats','ports','piers','roads','road_sections','ferries','crossings','lanes','playable_bridges','playable_roads','rim_routes','voyages','epochs']:
        assert not conn.execute(f'SELECT * FROM main.{table} EXCEPT SELECT * FROM baseline.{table}').fetchone(),table
        assert not conn.execute(f'SELECT * FROM baseline.{table} EXCEPT SELECT * FROM main.{table}').fetchone(),table
        print(table,conn.execute('select count(*) from '+table).fetchone()[0],'unchanged')
    print(conn.execute('select name,previous,width from rim_hydro where name in ("印度河","拉维河","奇纳布河","象泉河")').fetchall())
print('Raster round trips OK')

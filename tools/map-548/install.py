"""Install a verified set. Also update the GIS portal when the 5.45 viewer is present."""
from pathlib import Path
import csv, shutil, hashlib, json, gzip, sqlite3, subprocess, sys
import numpy as np
import fiona, rasterio
from rivers import gis,rim,z,out

def copy(src,dst):
    pending=dst.with_suffix(dst.suffix+'.tmp')
    shutil.copyfile(src,pending)
    pending.replace(dst)

def install():
    assets=Path('game/assets/map-426')
    rows=list(csv.reader((out/'panels.tsv').open(),delimiter='\t'))[1:]
    assert len(rows)==198 and len((out/'seams.tsv').read_text().splitlines())==365
    assert len((out/'epochs.tsv').read_text().splitlines())==31
    record=[]
    for name,digest in rows:
        name=name if name.endswith('.webp') else name+'.webp'
        src=z/'tiles'/name
        assert hashlib.sha256(src.read_bytes()).hexdigest()==digest
        record.append((src,assets/name))
    for src,dst in record:
        if dst.read_bytes()!=src.read_bytes():copy(src,dst)
    print('Installed 196 panels and 2 overview levels')

def publish():
    root=Path('build/m503/public')
    host=root/'map545'
    page=host/'map548'
    page.mkdir(parents=True,exist_ok=True)
    for file in ('ecoregions.tif','water.tif','ecoregions.tsv','widths.tsv','outlets.tsv'):
        copy(out/file,page/file)
    copy(Path(__file__).with_name('index.html'),page/'index.html')
    with (page/'prior.webp').open('wb') as f:
        subprocess.run(['git','show','9c3be05c:game/assets/map-426/expanded.webp'],stdout=f,check=True)
    for target in [host,root/'map510',root/'map514',page]:
        if not target.exists():continue
        copy(out/'world.gpkg',target/'world.gpkg')
        copy(Path('game/assets/map-426/expanded.webp'),target/'expanded.webp')
    with rasterio.open(out/'water.tif') as f:water=f.read(1)
    with rasterio.open(out/'ecoregions.tif') as f:eco=f.read(1)
    (page/'water.gz').write_bytes(gzip.compress(np.packbits(water,axis=1,bitorder='little').tobytes(),mtime=0))
    (page/'eco.gz').write_bytes(gzip.compress(eco.astype('<u2').tobytes(),mtime=0))
    with sqlite3.connect(out/'world.gpkg') as c:
        towns=c.execute('SELECT i.x,i.y,d.name FROM district_index i JOIN district_shapes d ON i.revision=d.revision WHERE i.epoch=20810').fetchall()
    active=[gis['roads'][i] for i in gis['dates']['20810']['roads']]
    open_ports={b for a,b,parts,pier in active if pier}
    paths=[p for k,p,event in gis['paths'].values() if not event and k!='explore']
    lines=dict(roads=[(flag,ps) for a,b,parts,pier in active for flag,ps in (parts+([(0,pier)] if pier else []))],
               towns=towns,ports=[v[0] for k,v in gis['ports'].items() if k in open_ports],paths=paths,
               rim=rim['routes'],ferries=gis['ferries'])
    (page/'lines.json').write_text(json.dumps(lines,ensure_ascii=False,separators=(',',':')))
    if (host/'index.html').exists():
        html=(host/'index.html').read_text()
        if 'href="map548/' not in html:
            (host/'index.html').write_text(html.replace('</header>','<a href="map548/">水系植被 5.48</a></header>',1))
        # Same relief as 5.45, water downsampled directly from the signed grid.
        dem=np.load('docs/verification/map-514/terrain.npz')['dem'].astype('f')
        from scipy.ndimage import gaussian_filter
        gy,gx=np.gradient(gaussian_filter(dem,.75))
        shade=np.clip((gy+gx)/450,-.42,.36)
        wet=water.reshape(1050,16,1092,16).mean(axis=(1,3))>=.26
        levels=np.array([[0,136,169,113],[300,101,151,104],[850,95,120,82],[1450,142,128,95],
                         [2600,165,145,126],[4100,194,184,166],[5800,237,239,234]])
        rgba=np.full((*dem.shape,4),255,dtype='u1')
        for i,color in enumerate([28,101,135]):
            rgb=np.interp(dem,levels[:,0],levels[:,i+1])*(1+shade)
            rgba[:,:,i]=np.where(wet,color,np.clip(rgb,0,255))
        rgba.tofile(host/'terrain.rgba')
    if (root/'map510/hydro.geojson').exists():
        with fiona.open(out/'world.gpkg',layer='rim_hydro') as src:
            from fiona.model import to_dict
            geo=[to_dict(r) for r in src]
        (root/'map510/hydro.geojson').write_text(json.dumps(dict(type='FeatureCollection',features=geo),ensure_ascii=False))
    print(page,len(towns),'towns',len(open_ports),'active port approaches')

if __name__=='__main__':
    if '--gis-only' not in sys.argv:install()
    publish()

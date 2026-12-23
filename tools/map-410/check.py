"""Check the exported files, including independent reads at tile edges."""
from contextlib import ExitStack
import gzip
import json
import numpy as np
import rasterio
from terrain import B, OUT, W, H, gradients, spacing, NOTICE


def raster(stem, bands, shape):
    with rasterio.open(OUT/('d22-'+stem+'.tif')) as ds:
        assert ds.crs.to_epsg()==4326 and ds.bounds==(114,35,120,40)
        assert ds.count==bands and ds.shape==shape and ds.tags()['source']==NOTICE
        a=ds.read()
        assert np.isfinite(a).all()
        return a


def raw_checks(z):
    # Direct quadrature at a centre, both edges and SE corner of each tile.
    weights=np.ones(11)
    weights[[0,-1]]=.5
    errors=[]
    with ExitStack() as stack:
        sources={}
        for i in range(5):
            for j in range(6):
                if (i,j)==(1,5):
                    continue
                path=B/'raw'/f'Copernicus_DSM_COG_10_N{39-i}_00_E{114+j}_00_DEM.tif'
                sources[i,j]=stack.enter_context(rasterio.open(path))
        for i in range(5):
            for j in range(6):
                for r,c in [(180,180),(359,180),(180,359),(359,359)]:
                    y,x=i*360+r,j*360+c
                    rows=np.minimum(10*y+np.arange(11),10*H-1)
                    cols=np.minimum(10*x+np.arange(11),10*W-1)
                    values=np.zeros((11,11))
                    for u in np.unique(rows//3600):
                        for v in np.unique(cols//3600):
                            if (u,v)==(1,5):
                                continue
                            a,b=rows//3600==u,cols//3600==v
                            rr,cc=rows[a]%3600,cols[b]%3600
                            window=((rr[0],rr[-1]+1),(cc[0],cc[-1]+1))
                            sub=sources[u,v].read(1,window=window)
                            values[np.ix_(a,b)]=sub[np.ix_(rr-rr[0],cc-cc[0])]
                    errors.append(abs(weights@values@weights/100-z[y,x]))
    assert max(errors)<.001
    print('Direct source samples',len(errors),'max error (m)',max(errors))


def sites(mask):
    points=json.loads((OUT/'sites.geojson').read_text())['features']
    net=json.loads((OUT/'network.json').read_text())
    refs={t['id']:t for t in net['towns']+net['ports']}
    assert len(points)==len(refs)==43
    errors=[]
    water,display,outside,land=[],[],[],[]
    def wet(x,y):
        return mask[int((y-300)*8),int((x-1092)*8)]
    for p in points:
        info=p['properties']
        ref=refs.pop(info['id'])
        x,y=ref['p'] if 'p' in ref else (ref['a'],ref['b'])
        lon,lat=p['geometry']['coordinates']
        errors.extend([abs((lon-72)*26-x),abs((50-lat)*30-y)])
        assert (x,y)==(info['eqc_x'],info['eqc_y'])
        a,b=info['display_x'],info['display_y']
        assert (a,b)==(ref.get('x',x),ref.get('y',y))
        if 'p' in ref:
            if not wet(x,y):
                land.append(ref['id'])
            continue
        if wet(x,y):
            water.append(ref['name'])
        if not (1092<=a<1248 and 300<=b<450):
            outside.append(ref['name'])
        elif wet(a,b):
            display.append(ref['name'])
    assert not refs and max(errors)<.001
    print('Coordinate round trips',len(points),'max error (EQC)',max(errors))
    print('Registered on game water',water,'display on game water',display,
          'display outside',outside,'ports on dry mask',land)


z,slope,relief=raster('terrain',3,(H,W))
form,=raster('forms',1,(H,W))
mask,=raster('water',1,(1200,1248))
assert mask.tobytes()==(B/'banks.raw').read_bytes()
wet=mask[np.ix_((2*np.arange(H)+1)*1200//(2*H),(2*np.arange(W)+1)*1248//(2*W))]
assert np.array_equal(form==0,wet!=0) and form.max()==6
assert np.all(wet[360:720,1800:]) and np.all(z[360:719,1800:]==0)
packed=gzip.decompress((OUT/'layers.bin').read_bytes())
for offset,dtype,expected in [(0,'<i2',np.rint(z)),(2,'<u2',np.rint(relief)),
                              (4,'<u2',np.rint(slope*10)),(6,'u1',form)]:
    assert np.array_equal(np.frombuffer(packed,dtype,W*H,offset*W*H),expected.ravel())
assert packed[8*W*H:]==mask.tobytes()
dx,dy=spacing(37.5)
_,_,theta=gradients(np.add.outer(np.arange(31)*dy*.2,np.arange(32)*dx*.1),dx,dy)
err=np.abs(theta-np.degrees(np.arctan(np.hypot(.2,.1)))).max()
assert err<.01
print('Synthetic slope max error (deg)',err)
print('GeoTIFF / packed layers matched',z.size,'cells. Below -10 m',int((z< -10).sum()))
raw_checks(z)
sites(mask)

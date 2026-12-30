"""Offline spherical equal-area chart. No geographic downloads at game time."""
import hashlib
import json
from pathlib import Path
from struct import unpack_from
import subprocess
from zipfile import ZipFile
import numpy as np
from scipy.ndimage import map_coordinates
from build_portrait_manifest import png_pixels

GAME = Path(__file__).resolve().parent
SOURCE = GAME/'map-source'
PROJECTION = dict(lon=111.25, lat=28.7, radius=6371.009, units=0.301, origin=[676,512])
W, H, STEP = 1352, 1024, 2
R = PROJECTION['radius']*PROJECTION['units']
LON, LAT = np.radians([PROJECTION['lon'], PROJECTION['lat']])
SIN, COS = np.sin(LAT), np.cos(LAT)


def forward(coords):
    lon,lat = np.moveaxis(np.radians(coords),-1,0)
    east = lon-LON
    factor = R*np.sqrt(2/(1+SIN*np.sin(lat)+COS*np.cos(lat)*np.cos(east)))
    x = factor*np.cos(lat)*np.sin(east)
    y = factor*(COS*np.sin(lat)-SIN*np.cos(lat)*np.cos(east))
    return np.stack([W/2+x,H/2-y],axis=-1)


def inverse(x,y):
    x,y = (x-W/2)/R,(H/2-y)/R
    r2 = x*x+y*y
    c,f = 1-r2/2,np.sqrt(1-r2/4)
    lat = np.arcsin(c*SIN+y*f*COS)
    lon = LON+np.arctan2(x*f,c*COS-y*f*SIN)
    return np.degrees(lon),np.degrees(lat)


def read(cache,name,url,digest,fetch):
    path = cache/name
    if fetch and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        raw = subprocess.check_output(['curl','--max-time','90','-fsSL',url])
        if hashlib.sha256(raw).hexdigest()!=digest:
            raise ValueError('Source has changed: '+name)
        path.write_bytes(raw)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError('Invalid data: '+name)
    return path


def elevations(cache,fetch):
    # Tile columns 46..56, rows 23..29 in zoom-6 Web Mercator.
    y,x = np.ogrid[:H,:W]
    lon,lat = inverse(x+.5,y+.5)
    return resample_elevations(cache,fetch,lon,lat,'geographic-tiles.sha256',(46,23,56,29))


def resample_elevations(cache,fetch,lon,lat,manifest,tiles):
    x0,y0,x1,y1 = tiles
    dem = np.full(((y1-y0+1)*256,(x1-x0+1)*256),np.nan,dtype=np.float32)
    for row in (SOURCE/manifest).read_text().splitlines():
        digest,filename = row.split()
        x,y = map(int,Path(filename).stem.split('-'))
        url = f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/6/{x}/{y}.png'
        path = read(cache,'tiles/'+filename,url,digest,fetch)
        _,raw = png_pixels(path.read_bytes(),(256,256))
        rgb = np.frombuffer(raw,dtype=np.uint8).reshape(256,256,4).astype(np.float32)
        i,j = (x-x0)*256,(y-y0)*256
        dem[j:j+256,i:i+256] = rgb[:,:,0]*256+rgb[:,:,1]+rgb[:,:,2]/256-32768
    tx = (lon+180)*16384/360-x0*256-.5
    ty = (1-np.arcsinh(np.tan(np.radians(lat)))/np.pi)*8192-y0*256-.5
    z = map_coordinates(dem,[ty,tx],order=1,cval=np.nan)
    if not np.isfinite(z).all():
        raise ValueError('Incomplete terrain')
    return np.maximum(0,z).round().astype('<u2')


def vectors(cache,key,fetch,bounds=(82,11,140,45)):
    west,south,east,north = bounds
    # Use the fixed archive members directly, including multipart shapes.
    digest = json.loads((SOURCE/'geographic-vectors.json').read_text())[key]
    stem = 'ne_10m_'+key
    url = 'https://naturalearth.s3.amazonaws.com/10m_physical/'+stem+'.zip'
    with ZipFile(read(cache,key+'.zip',url,digest,fetch)) as z:
        shp,dbf = (z.read(stem+'.'+ext) for ext in ['shp','dbf'])
    n,head,size = unpack_from('<IHH',dbf,4)
    fields,p = {},1
    for j in range(32,head-1,32):
        length = dbf[j+16]
        fields[dbf[j:j+11].split(b'\0')[0].decode().lower()] = slice(p,p+length)
        p += length
    pos = 100
    for i in range(n):
        _,words = unpack_from('>2i',shp,pos)
        start = pos+8
        pos = start+2*words
        kind,left,bottom,right,top,parts,count = unpack_from('<i4d2i',shp,start)
        if left>east or right<west or bottom>north or top<south:
            continue
        assert kind in (3,5)
        row = dbf[head+size*i:head+size*(i+1)]
        label = row[fields['name']].decode().rstrip('\0 ') if 'name' in fields else ''
        cut = np.frombuffer(shp,dtype='<i4',offset=start+44,count=parts)
        points = np.frombuffer(shp,dtype='<f8',offset=start+44+parts*4,count=count*2).reshape(-1,2)
        for line in np.split(points,cut[1:]):
            x,y = line.T
            if min(x)<east and max(x)>west and min(y)<north and max(y)>south:
                yield label,line


def polygon(grid,points,value):
    # Even/odd fill of a projected polygon, at cell centres.
    x,y = np.asarray(points).T
    u,v = np.roll(points,1,axis=0).T
    for j in range(max(0,int(min(y)/2)),min(grid.shape[0],int(max(y)/2)+1)):
        row = j*2+1
        w = (y>row)!=(v>row)
        hits = x[w]+(u[w]-x[w])*(row-y[w])/(v[w]-y[w])
        cols = np.ceil((np.sort(hits)-1)/2).astype(int).clip(0,grid.shape[1])
        for a,b in cols.reshape(-1,2):
            if value is None:
                grid[j,a:b] ^= True
            else:
                grid[j,a:b] = value


def shore(cache,fetch):
    grid = np.zeros((H//2,W//2),dtype=bool)
    for _,ring in vectors(cache,'land',fetch):
        # Bound distant arcs before projection so the antipode never wraps through Asia.
        poly = np.clip(ring,[65,1],[159,60])
        poly = poly[np.any(poly!=np.roll(poly,1,axis=0),axis=1)]
        if len(poly)>2:
            polygon(grid,forward(poly),None)
    return grid

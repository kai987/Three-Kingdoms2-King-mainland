"""Project numerical Mapzen elevations into campaign coordinates for the offline painter.

Reconstruction only. The checked-in grid is independent of save state and CI.
Data sources and attributions are in docs/map-25.md. No change to map-relief.js.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import urllib.request
import zlib

import numpy as np
from scipy.interpolate import RBFInterpolator, RectBivariateSpline
from scipy.ndimage import map_coordinates

from build_portrait_manifest import png_pixels

GAME = Path(__file__).resolve().parent
SOURCE = GAME / 'map-source'
TILES = 'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/6/{}/{}.png'
# Some game markers (notably Hedong) lie on the opposite side of the river
# from their geographic reference. Avoid folding the terrain around those pins.
SKIP = set('hedong henei yunzhong xiangyang jianping guangwei yizhou zhuya luzon leping lean hepu'.split())
# Additional control points constrain unpopulated map edges and the Yellow River bend.
# x, y, degrees east, degrees north. These are cartographic choices.
TIES = [
    (0,0,93.8,42.2),(250,0,101.3,42.9),(510,0,109,42.6),(740,0,112.9,41.8),
    (950,0,116.8,41.8),(1140,0,121.9,42.8),(1352,0,128.4,43.5),
    (0,330,98.7,34.8),(0,495,99.5,30.7),(0,840,98.9,21.9),(0,1024,98.2,17.1),
    (245,1024,103,17.1),(710,1024,112.8,17.1),(1352,1024,127,17.1),
    (1352,280,128.2,35.6),(1320,516,124.8,29.7),(1080,660,119.1,25.6),
    (984,718,117.3,23.9),(842,779,115.2,22.7),(626,813,110.9,21.7),
    (440,875,106.8,20.1),(226,806,103.5,22.8),
    (384,159,106.5,39.1),(514,105,108.9,39.8),(632,139,110.9,39.3),
    (624,225,110.6,37.4),(615,293,110.4,35.5),(630,322,110.46,34.84),
    (665,176,111.08,37.9),(685,184,111.65,37.68),(707,185,112.33,37.58),
    (677,224,111.07,37.13),(699,228,111.77,36.94),(709,209,112.08,37.38),
    (686,263,111.47,36.29),(644,292,110.78,35.61),
    (761,180,113.65,37.81),(750,237,113.58,36.81),(711,297,112.6,35.2),
    (773,268,114.03,35.92),(753,320,113.69,34.87),(665,316,111.9,34.9),
    (530,321,109.41,34.52),(503,362,108.99,33.88),(546,396,109.81,33.11),
    (715,427,112.18,32.1),(328,491,105.25,30.7),(282,390,104.95,33.41),
]


def elevations(folder, fetch):
    dem = np.full((7*256,8*256), np.nan, dtype='f')
    for line in (SOURCE/'elevation-tiles.sha256').read_text().splitlines():
        digest, filename = line.split()
        x,y = map(int,Path(filename).stem.split('-'))
        path = folder/filename
        if not path.exists() and fetch:
            raw = urllib.request.urlopen(TILES.format(x,y),timeout=30).read()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError(f'{filename} has changed')
            path.write_bytes(raw)
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f'Invalid tile {filename}')
        _, data = png_pixels(raw,(256,256))
        # Terrarium is a height encoding, not a photograph or a rendered map.
        rgb = np.frombuffer(data,dtype=np.uint8).reshape(256,256,4)
        z = rgb[:,:,0].astype('f')*256 + rgb[:,:,1] + rgb[:,:,2]/256 - 32768
        a,b = (x-48)*256, (y-23)*256
        dem[b:b+256,a:a+256] = z
    return dem


def project(dem):
    catalog = json.loads((GAME/'data/campaigns/200-01.json').read_bytes())
    ties = [(*city['position'],*catalog['city_coordinates'][city['id']])
            for city in catalog['cities'] if city['id'] not in SKIP] + TIES
    grid = json.loads((GAME/'map-relief.js').read_text().split('=',1)[1].strip(' ;\n'))
    cells = np.array([v>>6 for v in base64.b64decode(grid['runs']) for _ in range((v&63)+1)])
    land = (cells.reshape(512,676)!=0).repeat(2,0).repeat(2,1)
    coords = np.array(ties)
    # Fit the broad sheet on a 4-unit mesh then interpolate. Smoothing limits
    # distortion where individual nearby towns are displaced by the UI.
    warp = RBFInterpolator(coords[:,:2], coords[:,2:], smoothing=510)
    yy,xx = np.mgrid[0:1025:4,0:1353:4]
    points = warp(np.column_stack((xx.ravel(), yy.ravel()))).reshape(*xx.shape,2)
    lon,lat = [RectBivariateSpline(yy[:,0],xx[0,:],points[:,:,i])(
        np.arange(1024)+.5,np.arange(1352)+.5) for i in range(2)]
    y,x = np.ogrid[:1024,:1352]
    # Register the Fen valley against the existing river path. The old map
    # leaves an exaggerated gap between Jinyang and the channel. Compress
    # that gap locally by sampling the same DEM further to the east.
    water = json.loads((GAME/'config/water-corrections.json').read_bytes())
    fen = next(r['points'] for r in water['regional_rivers'] if r['id']=='fen')
    axis = np.interp(y, [p[1] for p in fen], [p[0] for p in fen])
    delta = np.interp(y,[147,163,175,187,199,213,235,255,270,282,291,307],
                        [0,10,19,13,6,0,-4,-2,2,8,13,0])
    displacement = delta*np.maximum(0,1-np.abs((x-axis)/39))**1.4
    points = [np.broadcast_to(y,lon.shape),x+displacement]
    lon,lat = [map_coordinates(a,points,order=1) for a in (lon,lat)]
    # The game draws islands at different scales from the mainland. Map
    # their spines separately. Only the historical land grid defines coast.
    south = json.loads((GAME/'config/southern-29.json').read_bytes())
    # The same latitude bands register the East China Sea capes and ridges.
    bands,rows,origin,scale = np.array(south['projection']['east']).T
    phi = np.interp(y,rows[::-1],bands[::-1])
    coastal_lon = np.interp(phi,bands,origin)+(x-1104)/np.interp(phi,bands,scale)
    blend = np.clip(np.minimum.reduce(np.broadcast_arrays(
        (y-434)/26,(736-y)/35,(x-932)/70,(coastal_lon-116.9)/.6)),0,1)
    lat += blend*(phi-lat)
    lon += blend*(coastal_lon-lon)
    for region,cx,cy,e,n,sx,sy,tilt in [
            ((x>=1124)&(x<1196)&(y>=642)&(y<790),*south['projection']['taiwan']),
            ((x>=526)&(x<670)&(y>=835)&(y<1010),*south['projection']['hainan']),
            ((x>=1074)&(x<1200)&(y>=884),*south['projection']['luzon'])]:
        lon[region]=(e+(x-cx+tilt*(y-cy))/sx)[region]
        lat[region]=np.broadcast_to(n-(y-cy)/sy,lat.shape)[region]
    cx,cy,e,n,sx,sy = south['projection']['ryukyu']
    area = (x>=1196)&(y>=566)&(y<728)
    lon[area] = np.broadcast_to(e+(x-cx)/sx,lon.shape)[area]
    lat[area] = np.broadcast_to(n-(y-cy)/sy,lat.shape)[area]
    # Match the existing Viet Tri–Hanoi–Gulf alignment. Blend the margins
    # into the campaign warp so that the uplands join Laos continuously.
    weight=np.clip(np.minimum((y-796)/50, (122-abs(x-402))/46),0,1)
    coastal_lon=105.85+(x-387)/45
    lon += weight*(coastal_lon-lon)
    lat += weight*(21.03-(y-853-np.interp(coastal_lon,[106.65,108.3],[0,20]))/42-lat)
    # Compress latitude only near the southern margin, fitting the two
    # Khorat Plateau basins into the existing map without moving cities.
    cx,cy,e,n,sx,sy = south['projection']['isan']
    d = np.minimum(np.minimum((x-56)/80,(369-x)/67),(y-864)/55)
    blend = np.clip(d,0,1)
    lon += blend*(e+(x-cx)/sx-lon)
    lat += blend*(n-(y-cy)/sy-lat)
    tx = (lon+180)*16384/360-48*256-.5
    ty = (1-np.arcsinh(np.tan(np.radians(lat)))/np.pi)*8192-23*256-.5
    meters = map_coordinates(dem,[ty,tx],order=1,cval=np.nan)
    missing=np.count_nonzero(~np.isfinite(meters[land]))
    if missing:
        raise ValueError(f'Missing terrain for {missing} land points')
    meters[~land]=0
    # An ancient coastal plain may be below present-day sea level.
    return np.rint(np.maximum(0,meters)).astype('<u2').tobytes()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('cache',type=Path)
    parser.add_argument('--fetch',action='store_true',help='Download pinned public Terrarium tiles into cache')
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    if args.fetch:
        args.cache.mkdir(parents=True,exist_ok=True)
    grid=project(elevations(args.cache,args.fetch))
    path=SOURCE/'regional-metres.zlib'
    if args.check:
        if zlib.decompress(path.read_bytes())!=grid:
            raise ValueError('Geographic projection differs')
    else:
        path.write_bytes(zlib.compress(grid,9))
    print('1352 x 1024 elevation grid (metres), raw SHA-256',hashlib.sha256(grid).hexdigest())

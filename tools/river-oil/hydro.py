"""Read-only Pearl River check against the sealed HydroRIVERS Asia survey."""
import csv
from hashlib import sha256
from pathlib import Path
import cv2
import fiona
import numpy as np
from PIL import Image
import rasterio
from scipy.ndimage import distance_transform_edt
import shapely as sh
from terrain import read, water

ROOT = Path('docs/verification/river-oil')
ASIA = Path('build/m548/asia.zip')
TILES = Path('game/assets/map-426')
X,Y,W,H = 1031,786,76,72
START = {'西江':41070954,'北江':41048375,'東江':41073920,'流溪河':41066510,'潭江':41111469}
SEASONS = ['spring','summer','autumn','winter']


def rivers():
    with ASIA.open('rb') as f:
        h = sha256()
        for block in iter(lambda:f.read(1<<20),b''):
            h.update(block)
        assert h.hexdigest()=='29780b0a75f90024f22e7e2029e5e3045f7325cda0528db65c5cc4c864b98525'
    with fiona.open(f'zip://{ASIA.resolve()}!HydroRIVERS_v10_as_shp/HydroRIVERS_v10_as.shp') as ds:
        rows = {r.properties['HYRIV_ID']:(r.properties['NEXT_DOWN'],r.geometry.coordinates)
                for r in ds.filter(bbox=(111.6,21.6,114.3,23.7))}
    for name,k in START.items():
        ids,coords = [],[]
        while k:
            assert k not in ids
            ids.append(k)
            k,points = rows[k]
            assert not coords or np.allclose(coords[-1],points[0])
            coords.extend(points)
        points = (np.asarray(coords)-[72,50])*[26,-30]-[X,Y]
        assert np.all(points>=0) and np.all(points<[W,H])
        yield name,ids,points


def wet(rgb):
    r,g,b = rgb[:,:,:3].astype('i2').transpose(2,0,1)
    return ((b>r+21)&(g>r+16)).astype('u1')


def masks(X=X, Y=Y, W=W, H=H):
    mask = water(X,Y,W,H)
    with rasterio.open('docs/verification/map-554/water.tif') as ds:
        world = ds.read(1)
    cv2.floodFill(world,None,(519,10800),2,flags=4)
    a,b = (Y+300)*8,(X+312)*8
    yield 'GIS',8,mask,world[a:a+H*8,b:b+W*8]==2
    del world
    for season in SEASONS:
        base = TILES/('' if season=='autumn' else season)
        for name,u,v in [('world',0,0),('expanded',312,300)]:
            x,y=(X+u)*3,(Y+v)*3
            with Image.open(base/(name+'.webp')) as im:
                grid = wet(np.asarray(im)[y:y+H*3,x:x+W*3])
            yield season+'-'+name,3,grid,None
        grid = np.zeros((H*16,W*16),'u1')
        for j in range(Y//150,(Y+H-1)//150+1):
            for i in range(X//156,(X+W-1)//156+1):
                x,y=(156*i-X)*16,(150*j-Y)*16
                l,t=max(0,x),max(0,y)
                r,b=min(W*16,x+2496),min(H*16,y+2400)
                with Image.open(base/f'eqc-{i}-{j}.webp') as im:
                    assert im.size==(2498,2402)
                    grid[t:b,l:r]=wet(np.asarray(im)[t-y+1:b-y+1,l-x+1:r-x+1])
        yield season+'-detail',16,grid,None


def shipping():
    """Join the deployed river and bay using the exact shared reach endpoint."""
    data = read('gis-data')
    segments = [data['paths'][key][1] for key in ('611,793:737,796','737,796:796,824')]
    assert segments[0][-1]==segments[1][0]
    return sh.LineString(np.array(segments[0]+segments[1][1:])-[X,Y]).intersection(sh.box(.2,0,W,H))


def figure(routes):
    import rasterio.features
    def line(points):
        return 'M'+' '.join(f'{x*16:.1f},{y*16:.1f}' for x,y in points)
    # Vectorize the actual grid cells, without widening the river for display.
    mask=water(X,Y,W,H)
    outlines=''.join(line(np.array(ring)/8)+'Z' for poly,value in rasterio.features.shapes(mask,mask=mask!=0)
                     for ring in poly['coordinates'])
    svg=['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1296 1290" width="1296" height="1290">
<title>珠江下游　游戏水面与现代河网</title>
<rect width="1296" height="1290" fill="#f8f6ed"/>
<g font-family="PingFang SC,Microsoft YaHei,sans-serif" fill="#173944">
<text x="40" y="50" font-size="33" font-weight="bold">珠江下游 ｜ 游戏水面与现代河网</text>
<g font-size="21">
<rect x="40" y="78" width="42" height="19" fill="#377987"/>
<text x="94" y="95">游戏水面</text>
<path d="M240 87h43" stroke="#ffe6a2" stroke-width="8"/><text x="298" y="95">游戏主航线</text>
<path d="M470 87h43" stroke="#aa3726" stroke-width="5" stroke-dasharray="10 4"/><text x="528" y="95">HydroRIVERS 现代参考线（五条下游样本）</text>
<text x="1256" y="95" text-anchor="end">北 ↑</text></g>
<g transform="translate(40 118)"><rect width="1216" height="1152" fill="#e9e3d3"/>''',
        f'<path fill="#377987" fill-rule="evenodd" d="{outlines}"/>']
    for lon in (112,113,114):
        x=((lon-72)*26-X)*16
        svg.append(f'<path d="M{x} 0v1152" stroke="#173944" opacity=".25"/><text x="{x+10}" y="25" font-size="18">{lon}°E</text>')
    for lat in (22,23):
        y=((50-lat)*30-Y)*16
        svg.append(f'<path d="M0 {y}h1216" stroke="#173944" opacity=".25"/><text x="1160" y="{y-8}" font-size="18">{lat}°N</text>')
    svg.append(f'<path fill="none" stroke="#ffe6a2" stroke-width="5" d="{line(shipping().coords)}"/>')
    for river,ids,points in routes:
        path=line(points)
        svg.append(f'<path d="{path}" fill="none" stroke="#fffae9" stroke-width="6"/>')
        svg.append(f'<path d="{path}" fill="none" stroke="#aa3726" stroke-width="4" stroke-dasharray="11 4"/>')
    svg.append('<g font-size="25" font-weight="bold" paint-order="stroke" stroke="#f8f6ed" stroke-width="5">')
    for name,x,y in [('西江',64,263),('北江',354,70),('东江',1002,276),('流溪河',732,231),('潭江',328,724)]:
        svg.append(f'<text x="{x}" y="{y}">{name}</text>')
    x,y=(np.array(read('gis-data')['dates']['18402']['sites']['nanhai'][0])-[X,Y])*16
    svg.append(f'<circle cx="{x}" cy="{y}" r="7"/><text x="{x-68}" y="{y-12}">番禺</text>')
    svg.append('''</g><g fill="#e6f3f1" font-size="22"><text x="610" y="1048">现代样线标示下游干流，西江与北江下段共线。</text>
<text x="610" y="1086">红线不能直接作为汉末岸线或各口门的位置。</text></g>
</g></g></svg>''')
    (ROOT/'pearl.svg').write_text('\n'.join(svg)+'\n')


def check(routes):
    results=[['view','river','start','mouth','samples','wet','over_1_unit','max_units','mouth_units','connected','mouth_lon','mouth_lat']]
    missed=[['river','longitude','latitude','offset_units','nearest_sea_connected']]
    channels=[['view','samples','on_water','ocean_connected','max_offset_units']]
    course=shipping()
    witnesses=sh.get_coordinates(sh.line_interpolate_point(course,np.r_[np.arange(0,course.length,1/32),course.length]))
    for name,scale,grid,ocean in masks():
        assert grid.shape==(H*scale,W*scale)
        if ocean is None:
            labels=cv2.connectedComponents(grid,connectivity=4)[1]
            assert labels[-3,-3]
            ocean=labels==labels[-3,-3]
        d,nearest=distance_transform_edt(grid==0,return_indices=True)
        x,y=np.floor(witnesses*scale).astype(int).T
        wet_course=grid[y,x]
        connected=ocean[tuple(nearest[:,y,x])]
        assert connected.all() and max(d[y,x]) <= (1 if name.endswith('-detail') else 0), name
        channels.append([name,len(wet_course),sum(wet_course>0),sum(connected),round(max(d[y,x]/scale),3)])
        for river,ids,coords in routes:
            line=sh.LineString(coords)
            pts=sh.get_coordinates(sh.line_interpolate_point(line,np.r_[np.arange(0,line.length,.125),line.length]))
            x,y=np.floor(pts*scale).astype(int).T
            dist=d[y,x]/scale
            sea=ocean[tuple(nearest[:,y,x])]
            ll=(pts+[X,Y])/[26,-30]+[72,50]
            if name=='GIS':
                for p,m,s in zip(ll,dist,sea):
                    if m or not s:
                        missed.append([river,*p.round(5),round(m,3),int(s)])
            row=[name,river,ids[0],ids[-1],len(pts),sum(dist==0),sum(dist>1),round(dist.max(),3),
                 round(dist[-1],3),sum(sea),*ll[-1].round(5)]
            results.append(row)
            print(*row)
    for fn,rows in [('pearl',results),('offsets',missed),('shipping',channels)]:
        with (ROOT/(fn+'.tsv')).open('w') as out:
            csv.writer(out,delimiter='\t',lineterminator='\n').writerows(rows)


if __name__=='__main__':
    paths=list(rivers())
    check(paths)
    figure(paths)

"""Repair the five surveyed channels first. Roads never enter the water builder."""
from pathlib import Path
import hashlib
import json
import math
import shutil
import subprocess
import sys

import cv2
import numpy as np
import rasterio
from rasterio.windows import Window
import shapely as sh

BASE = '54fef0f3d7d6dbdee3319052b19f628966e1f32b'
OUT = Path('docs/verification/punjab')
WORK = Path('build/cross')
# River, survey station, full model width in 1/32 units (map-548 profiles).
# Fixed independently of any future road geometry.
REACHES = [
    ('Jhelum', 37.958, 519.833, 63),
    ('Chenab', 54.033, 526.033, 63),
    ('Ravi', 66.033, 545.798, 46),
    ('Beas', 82.267, 559.793, 53),
    ('Sutlej', 94.188, 570.337, 70),
]
X, Y, W, H = 29, 511, 75, 68
BOX = Window((X+312)*8, (Y+300)*8, W*8, H*8)
SITE = OUT/'punjab.tif'
cv2.setNumThreads(1)


def baseline():
    with rasterio.open('docs/verification/map-554/water.tif') as src:
        return src.read(1, window=BOX), src.window_transform(BOX)


def sources():
    import fiona
    archive = Path('build/m510/rivers_lake_centerlines.zip')
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == 'ded71b01870855ccfe19b51f2ec14c9bb48fae23c0e9f3c11974d426433b5c38'
    with fiona.open('zip://'+str(archive)) as f:
        lines = {r.properties['name']: sh.transform(sh.geometry.shape(r.geometry),
                 lambda p: (p-[72,50])*[26,-30]) for r in f.filter(bbox=(72,30,78,34))
                 if r.properties['name'] in {k for k,*_ in REACHES}}
    profiles = json.loads(Path('build/m548/profiles.json').read_text())
    result = {}
    for name,x,y,width in REACHES:
        pt = sh.Point(x, y)
        line = min(sh.get_parts(lines[name]),key=pt.distance)
        assert pt.distance(line)<.001
        delta, value = min((math.dist(((lon-72)*26,(50-lat)*30),(x,y)),v)
                           for _,key,_,ps,ws,_ in profiles if key==name
                           for (lon,lat),v in zip(ps,ws))
        assert delta<.26 and value==width
        t = line.project(pt)
        result[name] = np.round(sh.get_coordinates(sh.line_interpolate_point(
            line, t+np.arange(-64,65)/16)), 6).tolist()
    (OUT/'channels.json').write_text(json.dumps(result, separators=(',',':'))+'\n')


def restore():
    old, transform = baseline()
    wet = old.copy()
    lines = json.loads((OUT/'channels.json').read_text())
    for name,x,y,width in REACHES:
        # Reinstate only the missing part of the measured cross section,
        # easing into the existing banks. No subtraction from the original.
        i,j = int((x-X)*8),int((y-Y)*8)
        window = np.s_[j-40:j+40,i-40:i+40]
        yy,xx = np.mgrid[j-40:j+40,i-40:i+40]
        points = sh.points(X+(xx+.5)/8,Y+(yy+.5)/8)
        line = sh.LineString(lines[name])
        along = abs(sh.line_locate_point(line,points)-line.length/2)
        radius = width/64 * np.clip((4-along)/2,0,1)
        wet[window][sh.distance(line,points)<radius] = 1
        print(name, 'restored cells', int((wet[window]-old[window]).sum()))
    assert (wet>=old).all()
    with rasterio.open(SITE,'w',driver='GTiff',height=H*8,width=W*8,count=1,
                       dtype='uint8',transform=transform,crs='EPSG:4326',compress='DEFLATE') as dst:
        dst.write(wet,1)
    return old, wet


def split(points, wet):
    """Classify all open subintervals between grid crossings, retaining vertices."""
    parts=[]
    for p,q in zip(points,points[1:]):
        if p==q:
            continue
        cuts={0.,1.}
        for a,b in zip(p,q):
            for v in range(math.floor(min(a,b)*8)+1,math.ceil(max(a,b)*8)):
                cuts.add((v/8-a)/(b-a))
        def at(t):
            return [a+(b-a)*t for a,b in zip(p,q)]
        ordered=sorted(cuts)
        for t,u in zip(ordered,ordered[1:]):
            if u-t<1e-10:
                continue
            x,y=at((t+u)/2)
            flag=int(wet[math.floor(y*8),math.floor(x*8)])
            if not parts or flag!=parts[-1][0]:
                v=p if t==0 else [round(c,8) for c in at(t)]
                if parts and parts[-1][1][-1]!=v:
                    parts[-1][1].append(v)
                parts.append([flag,[v]])
        if parts[-1][1][-1]!=q:
            parts[-1][1].append(q)
    return parts


def register():
    with rasterio.open('docs/verification/map-554/water.tif') as src:
        wet=src.read(1,window=Window(2496,2400,156*8,720*8))
    with rasterio.open(SITE) as f:
        wet[Y*8:(Y+H)*8,X*8:(X+W)*8]=f.read(1)
    file=Path('game/map-gis-data.js')
    prefix,body=subprocess.check_output(['git','show',BASE+':'+str(file)]).decode().split('GameGISData=')
    gis=json.loads(body.rstrip(';\n'))
    road=gis['roads'][520]
    assert road[:2]==['taxila','mathura']
    pts=[p for _,ps in road[2] for p in ps]
    road[2]=split(pts,wet)
    spans=[ps for w,ps in road[2] if w]
    print('crossings',[(p[0],p[-1],round(math.dist(p[0],p[-1]),3)) for p in spans])
    assert len(spans)==5
    assert sh.LineString(pts).hausdorff_distance(sh.LineString([p for _,ps in road[2] for p in ps]))<1e-7
    revised=prefix+'GameGISData='+json.dumps(gis,ensure_ascii=False,separators=(',',':'))+';\n'
    if file.read_text() not in (prefix+'GameGISData='+body, revised):
        raise RuntimeError('Newer GIS data found. Rebase the crossing survey before writing.')
    file.write_text(revised)


def render(old,wet):
    # The Guangxin tile is in a different window. Recompute only the signed
    # distance field for panel 72 from the immutable 5.54 renderer inputs.
    work=WORK
    with rasterio.open('docs/verification/map-554/water.tif') as src:
        shape=src.shape
    shutil.copyfile('build/m554/shore.raw',work/'shore.raw')
    field=np.memmap(work/'shore.raw','<i2','r+',shape=shape)
    y,x=np.where(old!=wet)
    y,x=y+BOX.row_off,x+BOX.col_off
    y0,y1=y.min()-306,y.max()+307
    x0,x1=x.min()-306,x.max()+307
    m=(field[y0-300:y1+300,x0-300:x1+300]>0).astype('u1')
    m[y-y0+300,x-x0+300]=1
    d=cv2.distanceTransform(m,cv2.DIST_L2,5)-cv2.distanceTransform(1-m,cv2.DIST_L2,5)
    smooth=cv2.GaussianBlur(np.clip(d,-290,290),(9,9),1.1)
    fresh=np.rint(np.where(m,np.maximum(.23,smooth),np.minimum(-.23,smooth))*8).astype('<i2')[300:-300,300:-300]
    prev=field[y0:y1,x0:x1]
    # Keep the old far field outside the renderer 98-pixel riparian band.
    far=(fresh < -512) & (prev < -512)
    fresh[far]=prev[far]
    yy,xx=np.where(fresh!=prev)
    assert np.count_nonzero((prev>0)!=(fresh>0))==len(y)
    panels={(j+y0+dy)//1200*14+(i+x0+dx)//1248 for j,i in zip(yy,xx) for dx in (-3,3) for dy in (-3,3)}
    print("updated shore samples",len(yy))
    assert panels=={72},panels
    prev[:]=fresh
    field.flush()
    for s in ('spring','summer','autumn','winter'):
        (work/s).mkdir(exist_ok=True)
    for file in ('survey.h','draw.cpp'):
        (work/file).write_text((Path('build/m554')/file).read_text().replace('build/m554/',str(work)+'/'))
    subprocess.run(['clang++','-std=c++17','-O3','-ffp-contract=off','-Itools/map-512','-Itools/map-548',
                    '-Itools/map-553',str(work/'draw.cpp'),'-o',str(work/'draw')],check=True)
    subprocess.run([str(work/'draw'),'72'],check=True)


if __name__=='__main__':
    WORK.mkdir(parents=True,exist_ok=True)
    if '--sources' in sys.argv:
        sources()
    old,wet=restore()
    register()
    if '--draw' in sys.argv:
        render(old,wet)

"""Reconstruct a late Han estuary independently of ports and transport."""
from pathlib import Path
from hashlib import sha256
import json
import cv2
import fiona
import numpy as np
import rasterio
import rasterio.features as features
import shapely as sh
from hydro import rivers, ASIA, X as EAST, Y, W as WIDTH, H
X=1012
W=WIDTH+(EAST-X)
from terrain import water, compact

OUT = Path('docs/verification/estuary')
WORK = Path('build/estuary')
SITE = OUT/'delta.tif'
# Game EQC ground control vertices, x=26*(longitude-72), y=30*(50-latitude).
# Interpret Tang et al. fig 6, 2 ka panel at game scale. Deliberately retain
# the drowned eastern embayment and western channels around upland blocks.
BAYS = {
 'east':[(1077.7,810),(1079,807.6),(1082,807),(1085,805.9),(1088,806.6),(1090,807.6),
         (1089,809.6),(1086.7,811.4),(1085,813.3),(1085.1,816),(1086,818.1),
         (1084,825),(1082,824),(1080,819),(1077,815),(1074,812),(1073,810),(1075,809.4)],
 'west':[(1064,815),(1066.5,813.8),(1069,814.7),(1071,818.6),(1075.8,818.1),
         (1078,816.3),(1081,816),(1083.5,821.8),(1079.6,821.3),(1078,823),
         (1074,822),(1072,823.2),(1074.7,825.8),(1075,828),(1073,831.4),(1071,831),
         (1069,829.2),(1069.6,826),(1067.8,824.6),(1066,825.6),(1065,823.2),
         (1067.6,820.7),(1066.6,818.6)],
 'southwest':[(1069,825),(1072.4,826),(1072,830),(1070.4,832.2),(1071,834),(1070.2,837),
              (1071.8,840),(1070,842),(1068.8,837),(1069.1,835),(1068,832),(1068.9,829.9)],
 'southern':[(1070,829),(1073.8,828),(1076,830.9),(1079,831.8),(1082,830.7),(1082,835.4),
             (1076.8,835.9),(1074.9,834.3),(1075.1,832.7),(1072,832.2),(1071.5,830.8)]}
RIDGES = [
 [(1079.9,810),(1081,809.1),(1082.6,809.8),(1081.4,811),(1080,811.3)],
 [(1082.1,813),(1083.9,812),(1083.5,814.7),(1082.4,814.4)],
 [(1076.1,810.5),(1077.1,810.1),(1077.5,811.7),(1076.2,811.6)],
 [(1077.8,819.8),(1080,818.9),(1079.5,820.2),(1078.2,820.5)],
 [(1070.4,820.5),(1071.9,819.6),(1073,820.5),(1071.5,821.5)],
 [(1070.3,826),(1071.5,825.1),(1072.4,826.5),(1071.4,827.8),(1070.3,827)],
 [(1072.2,829.6),(1073,829.1),(1073.8,830.3),(1072.9,830.7)],
 [(1075.8,832.6),(1077,832.1),(1078,833.1),(1076.4,834)],
 [(1069,832.3),(1069.6,832),(1070.1,833.6),(1069.5,833.9)]]
# No artificial modern straight outlet. These short reaches bind the
# unmodified reference courses to the inferred tidal head and outer bay.
LINKS = {'tan-mouth':[(1063.6,825),(1065.1,824.3),(1067,824),(1069.8,825.4)],
         'west-mouth':[(1071,821),(1071.7,824),(1072,827),(1073.7,831.1),(1074.6,834.6),(1073.1,837.7)],
         'panyu':[(1067,808),(1069.4,809.9),(1071,811.7),(1074.2,812),(1078,814)],
         'east-mouth':[(1079,811),(1081.1,812.5),(1082.2,816.4),(1083,820)]}

def baseline():
    original=water(X,Y,W,H)
    with rasterio.open('docs/verification/map-564/guangxin.tif') as prior:
        j,i=prior.index(72+(X+.0625)/26,50-(Y+.0625)/30)
        assert j<=0 and i<=0
        original[-j:prior.height-j,-i:prior.width-i]=prior.read(1)
    return original

def upstream():
    # Follow actual directed reaches. The first branch continues east on
    # the receiving river until it meets the retained upper Xijiang.
    with fiona.open(f'zip://{ASIA.resolve()}!HydroRIVERS_v10_as_shp/HydroRIVERS_v10_as.shp') as src:
        reaches={r.properties['HYRIV_ID']:(r.properties['NEXT_DOWN'],r.geometry.coordinates)
                 for r in src.filter(bbox=(111,22.2,112.8,23.3))}
    for name,start,end in [('羅定江',41108016,41073169),('西江南江口段',reaches[41073169][0],41073171),
                           ('新興江',41105078,41079317)]:
        ids,p=[],[]
        k=start
        while True:
            assert k and k not in ids
            ids.append(k)
            k,points=reaches[k]
            assert not p or np.allclose(p[-1],points[0])
            p.extend(points)
            if ids[-1]==end:break
        yield name,ids,sh.LineString((np.array(p)-[72,50])*[26,-30])

def derive():
    old=baseline()
    with rasterio.open('docs/verification/map-554/water.tif') as f:
        t=f.window_transform(rasterio.windows.Window((X+312)*8,(Y+300)*8,W*8,H*8))
    tr=rasterio.Affine(.125,0,X,0,.125,Y)
    def mask(g):
        return features.rasterize([(g,1)],out_shape=old.shape,transform=tr,dtype='uint8')
    sea=sh.union_all([sh.Polygon(p).buffer(.45).buffer(-.45) for p in BAYS.values()])
    sea=sea.difference(sh.union_all([sh.Polygon(p).buffer(.13) for p in RIDGES]))
    terrain=np.memmap('build/m548/height.raw',dtype='<i2',mode='r',shape=(16800,17472))
    heights=terrain[(Y+300)*8:(Y+300+H)*8,(X+312)*8:(X+312+W)*8]
    # The old southbound phantom channel cuts across the watershed and
    # rejoins upstream of Gaoyao. Remove its entire footprint, tapering
    # the two former junctions into the surviving banks.
    loop=sh.Polygon([(1013,795),(1018,796),(1019.6,797.1),(1020.9,798.1),
                     (1022.5,798.6),(1024,798.25),(1026,800),(1036,804),
                     (1043,807.1),(1046,808.3),(1048,809.6),(1052,812),
                     (1052,831),(1013,831)])
    keep=old & (1-mask(loop))
    new=keep | (mask(sea) & (heights<75))
    rows=[]
    def add(name,kind,g,**more):
        ll=sh.transform(g,lambda c: (c/[26,-30])+[72,50])
        rows.append(dict(type='Feature',properties=dict(name=name,basis=kind,**more),geometry=json.loads(sh.to_geojson(ll))))
    add('delta','2ka interpretation, not a surveyed coastline',sea)
    for name,ids,p in rivers():
        line=sh.LineString(p+[EAST,Y])
        add(name,'HydroRIVERS reference',line,start=ids[0],end=ids[-1])
        if name in ('東江','潭江','西江','北江'):
            # Keep the two existing upper rivers, and model the lower channels.
            if name=='西江':
                line=line.intersection(sh.box(1045,802,1084,838))
            radius={'東江':.67,'潭江':.48,'北江':.68,'西江':.82}[name]
            reach=sh.simplify(line,.22).buffer(radius)
            new |= mask(reach)
            add(name,'interpreted channel',reach)
    add('南繞舊線','spurious connection removal window',loop)
    for name,ids,line in upstream():
        add(name,'HydroRIVERS reference',line,start=ids[0],end=ids[-1])
        reach=line.simplify(.09).buffer(.85 if name.startswith('西江') else .70)
        new |= mask(reach)
        add(name,'interpreted channel',reach)
    for k,p in LINKS.items():
        g=sh.LineString(p).buffer(.68)
        new |= mask(g)
        add(k,'inferred tidal link',g)
    # Discard isolated DEM pits outside the tidal network, retain prior lakes.
    tidal=new.copy()
    cv2.floodFill(tidal,None,(8*(1085-X),8*(843-Y)),2,flags=4)
    new=keep | (tidal==2)
    assert not np.any(new[(815-Y)*8:(829-Y)*8,(1014-X)*8:(1025-X)*8])
    assert np.count_nonzero(new<old)>0
    with rasterio.open(SITE,'w',driver='GTiff',height=H*8,width=W*8,count=1,
                       dtype='uint8',transform=t,crs='EPSG:4326',compress='DEFLATE') as dst:
        dst.write(new,1)
    (OUT/'inference.geojson').write_text(compact(dict(type='FeatureCollection',features=rows))+'\n')
    print('new tidal water cells',np.count_nonzero(new>old),'old water removed',np.count_nonzero(new<old),sha256(SITE.read_bytes()).hexdigest(),heights.min(),heights.max())

if __name__=='__main__':
    derive()

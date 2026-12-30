"""Use modern drainage topology only upstream of annotated historical controls."""
import hashlib, zipfile
from pathlib import Path
from shapely import LineString, Point
from shapely.ops import substring
import fiona

def constrain(features):
    bundle=Path('build/m422/asia.zip')
    assert hashlib.sha256(bundle.read_bytes()).hexdigest()=='29780b0a75f90024f22e7e2029e5e3045f7325cda0528db65c5cc4c864b98525'
    with zipfile.ZipFile(bundle) as z:
        for name in z.namelist():
            if not name.endswith('/'):z.extract(name,bundle.parent)
    shp=bundle.parent/'HydroRIVERS_v10_as_shp/HydroRIVERS_v10_as.shp'
    with fiona.open(shp) as dataset:
        def valley(first,stop):
            i=first
            pts=[]
            while i!=stop:
                assert i and len(pts)<50000
                f=dataset[i-40000001]
                assert f.properties['HYRIV_ID']==i
                pts.extend(f.geometry.coordinates)
                i=f.properties['NEXT_DOWN']
            return list(LineString(pts).simplify(.003).coords)

        # Both tributaries enter segment 40464706. Extend along the confluent
        # gorge to the exit, never use today's downstream course beyond it.
        for k,start,stop,prefix in [
            ('qing',40431600,40464706,[(113.43,37.51)]),
            ('zhuo',40473666,40464706,[(112.72,36.09)]),
            ('hutuo',40373886,40408526,[(113.65,39.28),(113.56,39.27)]),
            ('r149',40543485,40521408,[(109.93,34.11)]),
            ('r191',40551084,40594233,[(109.71,33.96)]),
            ('r140',40372965,40342504,[])]:
            a=features[k]
            p=prefix+valley(start,stop)
            if k=='hutuo':p+=a['p'][23:]
            if k=='r149':
                a['note']='洛水出上洛以北，经卢氏、宜阳至洛阳。上游改取洛南盆地，避免跨分水岭进入商洛丹江。'
            if k=='r140':
                orig=LineString(a['p'])
                p+=list(substring(orig,orig.project(Point(p[-1])),orig.length).coords)
                a['note']='桑干上游循朔州盆地东北出，经大同、洋河汇入方向。排除旧线穿越分水岭误入滹沱源区的部分。下游散流仍待核。'
            a.update(p=p,method='河谷约束',refs=a['refs']+['HR'])
        for k in ('qing','zhuo','zhang'):
            features[k]['refs'].append('SX')
        features['r191']['note']='原丹水参考误入汉水北支，改取商洛盆地、丹凤、武关以东的丹江河谷。库区汇口为谷轴推定。'
        a=features['zhang']
        a['p']=valley(40464706,40466212)+a['p'][3:]
        a['refs'].append('HR')
        for k in ('zhang','hutuo'):
            f=features[k]
            line=LineString(f['p'])
            f['anchors']=[(name,*line.interpolate(line.project(Point(x,y))).coords[0]) for name,x,y in f['anchors']]
            if k=='zhang':f['anchors'][0]=('交漳口',*f['p'][0])

"""Compile the opt-in campaign atlas and the common Bohai–Zhejiang coastal chart.
Run offline at the repository root. No map artwork or canonical travel costs are rewritten.
"""
from base64 import b64decode
import json
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree

from geographic_routes import cells, endpoints, parse, route, sea_mask

ROOT = Path(__file__).resolve().parent
cv2.setNumThreads(1)
# Only one hypothesis for Wa can occupy campaign slots. The historical viewer
# continues to offer both. Independent ports are separate tactical objectives.
LAND = {
    'desert': ['dunhuang xiyu shanshan yutian wucha', 'xiyu yanqi qiuci shule',
               'shule yutian', 'xiyu cheshi'],
    'mountain': ['yanqi cheshi', 'qiuci wusun yueban', 'wusun cheshi', 'wusun shule',
                 'taxila wucha', 'lelang gaya', 'rinan linyi', 'yongchang shan halin', 'halin pyu',
                 'pyu ksetra', 'ksetra jinlin', 'linyi funan', 'yamatai kuna'],
    'plain': ['taxila mathura tamralipti', 'yunzhong danhan east_xianbei buyeo yilou',
              'east_xianbei liucheng', 'buyeo xuantu', 'matsura ito na fumi', 'funan oceo', 'funan jinlin dunxun panpan langyaxiu'],
}
SEA = ['gaya tsushima iki matsura', 'na toma yamatai', 'linyi oceo',
       'oceo dunxun', 'panpan langyaxiu sidiao yediao', 'dunxun ksetra', 'ksetra tamralipti madurai anuradhapura', 'anuradhapura dunxun']
# Intermediate waypoints constrain the game corridors, not claims of measured journeys.
WAY = {
    'taxila:wucha': [(73.1,35.3),(74.4,35.9),(74.9,36.55),(75.4,36.85)],
    'taxila:mathura': [(74.3,32.1),(75.6,31.3),(77.2,28.6)],
    'mathura:tamralipti': [(80.4,26.45),(81.85,25.45),(85.15,25.6),(87.65,24.95)],
    'lelang:gaya': [(126.9,37.5),(127.5,36.3)], 'linyi:funan': [(107.6,14),(106,12)],
    'funan:jinlin': [(104.6,12.3),(103,13.5),(101,13.8)],
    'ksetra:jinlin': [(96.5,17.3),(97.9,16.7),(99.2,15.6)],
    'wusun:cheshi': [(81.5,43.8),(85.7,44.4)], 'shanshan:yutian': [(85.5,37.8),(83,37)],
}
# Embarkation points on the correct side of the Malay Peninsula and Kyushu.
PIERS = {'madurai:anuradhapura': [(79.1,9.25),(79.95,8.96)],
         'anuradhapura:dunxun': [(81.25,8.58),(98.29,10.35)],
         'ksetra:tamralipti': [(94.3,16),(88,21.5)],
         'tamralipti:madurai': [(88,21.5),(79.25,9.5)],
         'dunxun:ksetra': [(98.29,10.35),(95.26,16)],
         'langyaxiu:sidiao': [(101.29,7.05),(104.67,-1.24)],
         'na:toma': [(130.32,33.68),(134,34.56)],
         'toma:yamatai': [(134,34.56),(135.3,34.55)]}


def coast(atlas):
    # Decode the same physical grid used by the board. Move shared offshore
    # junctions together, keeping every quay and river mouth at its old pin.
    runs = np.frombuffer(b64decode(atlas['land']), dtype='u1')
    land = np.repeat(runs >> 6, (runs & 63)+1).reshape(512,676) > 0
    sea = sea_mask(land)
    depth = distance_transform_edt(sea)
    survey = json.loads(subprocess.check_output(['node','game/build_map_bridges.cjs','--atlas-paths'],cwd=ROOT.parent))
    keys = set()
    locked = set()
    for d, mode in survey['modes'].items():
        tag = endpoints(parse(d))
        if mode == 'sea':
            keys.update((tag,':'.join(tag.split(':')[::-1])))
        else:
            locked.update(tag.split(':'))
    paths = {k:np.array(v) for k,v in atlas['paths'].items() if k in keys}
    for k in atlas['paths'].keys()-keys:
        locked.update(k.split(':'))
    joins = {}
    for k,line in paths.items():
        if not (830<=line[:,0].mean()<=1100 and 90<=line[:,1].mean()<=542):
            locked.update(k.split(':'))
        for p,xy in zip(k.split(':'),line[[0,-1]]):
            if not (830<=xy[0]<=1100 and 90<=xy[1]<=542):
                locked.add(p)
            joins[p]=xy
    belt = cKDTree(np.argwhere((depth>=2)&(depth<=3))[:,::-1]*2+1)
    for k,xy in joins.items():
        if k not in locked:
            joins[k] = belt.data[belt.query(xy)[1]]
    result,rows = {},[]
    cost = np.minimum(10,np.maximum(0,depth-2.2)*.85)+np.maximum(0,1.9-depth)*.85
    for key,old in paths.items():
        if not (830<=old[:,0].mean()<=1100 and 90<=old[:,1].mean()<=542):
            continue
        a,b = (joins[k] for k in key.split(':'))
        if np.array_equal(a,b):
            line = np.array([a,b])
        else:
            line = route(a,b,sea,cost)
            for _ in range(2):
                u,v = line[:-1],line[1:]
                arcs = np.stack((.78*u+.22*v,.22*u+.78*v),axis=1)
                smooth = np.vstack((a,arcs.reshape(-1,2),b)).round(3)
                if not sea[cells(smooth)].all():
                    break
                line = smooth
        assert sea[cells(line)].all(), key
        result[key]=line.tolist()
        rows.append([key,*[round(float(depth[cells(p)].mean()),3) for p in (old,line)]])
    for k,p in paths.items():
        if k not in result:
            assert np.array_equal(p[[0,-1]],[joins[x] for x in k.split(':')]), k
    assert sum(r[2] for r in rows)<sum(r[1] for r in rows)
    return result,rows


def sites():
    places = {}
    for filename in ['west','maritime','frontiers']:
        for line in (ROOT/f'config/atlas/{filename}.txt').read_text().splitlines():
            if not line.strip() or line.startswith('#'):
                continue
            row=line.split('|')[0].split()
            region='X' if filename=='west' else row.pop(0)
            if region=='Q':
                continue
            key,name,seat,note,x,y=row
            if key in ('pyu','halin','ksetra'):
                name=seat
            if key=='cheshi':
                name='車師後部'
            places[key]=[name,seat,note,float(x),float(y),region]
    return places


def to_xy(pair):
    return np.array([(pair[0]-72)*26,(50-pair[1])*30])


def atlas_routes(places,land):
    old=json.loads((ROOT/'data/campaigns/208-10.json').read_text())
    coords={**old['city_coordinates'],**{k:v[3:5] for k,v in places.items()}}
    wet=sea_mask(land)
    depth=distance_transform_edt(wet)
    belt=cKDTree(np.argwhere(wet & (depth<=1))[:,::-1]+.5)
    cost=np.minimum(8,np.maximum(0,depth-3)*.45)
    result=[]
    for terrain,chains in {**LAND,'sea':SEA}.items():
        for chain in chains:
            stops=chain.split()
            for a,b in zip(stops,stops[1:]):
                key=a+':'+b
                if terrain!='sea':
                    result.append([a,b,terrain,WAY.get(key,[])])
                    continue
                pa,pb=PIERS.get(key,(coords[a],coords[b]))
                start,end=[belt.data[belt.query(to_xy(ll))[1]]*2 for ll in (pa,pb)]
                points=route(start,end,wet,cost)
                assert wet[cells(points)].all()
                path=[[round(72+x/52,5),round(50-y/60,5)] for x,y in points.tolist()]
                result.append([a,b,terrain,path])
    return result


def districts(land):
    # Split multi-site states by nearest seat. Count only land pixels, with
    # latitude correction. Tiny islands are below the resolution of some masks.
    rows=json.loads((ROOT/'map-history-data.js').read_text().split('=',1)[1].split(';')[0])
    by_id={r['id']:r for r in rows if r['region'] not in ('C','A','Q')}
    # These are stylised strategic catchments, clipped to the same land
    # mask as the original districts. No change to the historical overlay.
    for line in (ROOT/'config/atlas/frontiers.txt').read_text().splitlines():
        if not line or line.startswith('#'):
            continue
        left, polygon=line.split('|')
        _,key,_,_,_,lon,lat=left.split()
        points=[to_xy(tuple(map(float,p.split(',')))) for p in polygon.split()]
        by_id[key]=dict(ll=[float(lon),float(lat)],d='M'+'L'.join(f'{x:.3f},{y:.3f}' for x,y in points))
    out={}
    for k,r in by_id.items():
        if not r['d']:
            continue
        import re
        pts=np.array(re.findall(r'(-?[\d.]+),(-?[\d.]+)',r['d']),float)
        mask=np.zeros(land.shape,'uint8')
        cv2.fillPoly(mask,[np.rint(pts).astype('int32')],1)
        yy,xx=np.where(mask & land)
        keys=[k]+{'pyu':['halin','ksetra'],'funan':['oceo']}.get(k,[])
        closest=cKDTree([to_xy(by_id[i]['ll']) for i in keys]).query(np.c_[xx,yy])[1]
        for i,ident in enumerate(keys):
            selected=closest==i
            x,y=xx[selected],yy[selected]
            if not len(x):
                raise ValueError('No land for '+ident)
            mask.fill(0)
            mask[y,x]=1
            outlines=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
            rings=[cv2.approxPolyDP(v,.85,True).reshape(-1,2) for v in outlines]
            path=''.join('M'+'L'.join(str(u)+' '+str(v) for u,v in ring)+'Z' for ring in rings if len(ring)>=3)
            area=int(round((111.195**2/(26*30))*np.cos(np.deg2rad(50-(y+.5)/30)).sum()))
            out[ident]=[path,area]
    return out


if __name__=='__main__':
    original=json.loads((ROOT/'map-geography.js').read_text().split('=',1)[1].rstrip(';\n'))
    coastlines,report=coast(original)
    places=sites()
    land=cv2.imread(str(ROOT/'assets/map-wide-land.png'),-1)[:,:,3]>127
    routes=atlas_routes(places,land)
    chart=dict(coast=coastlines,sites={k:v[3:5] for k,v in places.items()},districts=districts(land))
    outputs={
        ROOT/'world-chart.js':'globalThis.GameWorldChart='+json.dumps(chart,ensure_ascii=False,separators=(',',':'))+';\n',
        ROOT.parent/'source/remake/world_sites.py':'"""Generated by game/build_world_chart.py. Coordinates in degrees."""\nSITES = '+repr(places)+'\nROUTES = '+repr(routes)+'\n',
        ROOT.parent/'docs/verification/map-225/coast.json':json.dumps(report,indent=1)+'\n',
    }
    for file,body in outputs.items():
        if '--check' in sys.argv:
            assert file.read_text()==body,file
        else:
            file.write_text(body)
    print(len(places),len(routes),len(report))

"""Compile the opt-in campaign atlas and the common Bohai–Zhejiang coastal chart.
Run offline at the repository root. No map artwork or canonical travel costs are rewritten.
"""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import zlib

import cv2
import numpy as np
from scipy.ndimage import binary_fill_holes, distance_transform_edt, find_objects, label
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
                 'pyu ksetra', 'ksetra jinlin', 'linyi funan', 'yamatai kuna',
                 'guonei okjeo dongye saro gaya', 'lelang okjeo', 'baekje dongye', 'mokji saro',
                 'xiping huangzhong liangshao shanshan', 'yutian zhangzhung taxila'],
    'plain': ['taxila mathura tamralipti', 'yunzhong danhan east_xianbei buyeo yilou',
              'east_xianbei liucheng', 'buyeo xuantu', 'matsura ito na fumi', 'funan oceo', 'funan jinlin dunxun panpan langyaxiu',
              'lelang baekje mokji gaya',
              'mathura saketa pataliputra campa tamralipti', 'mathura kausambi saketa',
              'kausambi pataliputra'],
}
SEA = ['gaya tsushima iki matsura', 'na toma yamatai', 'linyi oceo',
       'oceo dunxun', 'panpan langyaxiu sidiao yediao', 'dunxun ksetra', 'ksetra tamralipti madurai anuradhapura', 'anuradhapura dunxun']
# Intermediate waypoints constrain the game corridors, not claims of measured journeys.
WAY = {
    'xiping:huangzhong': [(101.53,36.68),(101.4,36.63)],
    'huangzhong:liangshao': [(101.1,36.43),(100.58,36.23),(100.49,35.88)],
    'liangshao:shanshan': [(99.23,35.68),(98.46,36.22),(97.3,36.4),(96.4,36.42),
                          (94.75,36.37),(93.06,37.18),(91.34,37.91),(89.91,38.52)],
    'yutian:zhangzhung': [(79.61,36.23),(79.48,35.19),(79.9,34.34),(80.1,32.5)],
    'zhangzhung:taxila': [(79.59,32.42),(78.5,33.15),(77.59,34.14),(76.73,34.43),
                          (75.6,35.28),(74.37,35.52),(73.34,34.77)],
    'mathura:saketa': [(78.6,27.1),(79.86,27.23),(80.88,26.86)],
    'mathura:kausambi': [(78.04,27.14),(79.04,26.78),(80.29,26.29)],
    'kausambi:saketa': [(81.84,25.55),(81.93,26.2)],
    'saketa:pataliputra': [(83.34,26.72),(84.4,26.04)],
    'kausambi:pataliputra': [(81.85,25.45),(83.02,25.32),(84.1,25.56)],
    'pataliputra:campa': [(85.7,25.46),(86.44,25.37)],
    'campa:tamralipti': [(87.68,24.95),(87.92,23.82)],
    # The direct Mathura to Tamralipti leg is retained for older saves only.
    'okjeo:dongye': [(127.25,39.15),(127.59,38.59),(128.32,38.02)],
    'dongye:saro': [(128.76,37.3),(128.87,36.66)],
    'lelang:okjeo': [(126.69,39.44)],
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
         # Keep the registered berths. At Dunxun two adjacent shore pixels
         # can otherwise trade places when the land mask is rebuilt.
         'oceo:dunxun': [(104.98077,10.11667),(99.25,10.51667)],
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


def mainland_relief(atlas, shape):
    """Match worldLookup's cell centres, without assuming any scenario owners."""
    from geographic_grid import forward
    runs = np.frombuffer(b64decode(atlas['districts']), dtype='u1')
    core = np.repeat(runs >> 6, (runs & 63)+1).reshape(512,676)
    y,x = np.indices(shape)
    coords = np.stack((72+(2*x+1)/26, 50-(2*y+1)/30), axis=-1)
    u,v = np.moveaxis((forward(coords)//2).astype(int),-1,0)
    inside = (u>=0)&(u<676)&(v>=0)&(v<512)
    projected = np.zeros(shape, dtype=core.dtype)
    projected[inside] = core[v[inside],u[inside]]
    return projected


def join_districts(owner, pins, mainland, surface):
    """Repair seams on the shared lattice, before generating the exclusive runs."""
    claimed = owner >= 0
    footprint = claimed | mainland
    # Close interior gaps only. Do not expand into open frontier or across sea.
    gaps = binary_fill_holes(footprint) & ~footprint & surface
    # Keep real islands. A split on the same connected land is a clipping
    # artefact unless the piece contains its own seat.
    masses,_ = label((footprint & surface) | gaps)
    for i,window in enumerate(find_objects(owner+1)):
        board = owner[window]
        parts,n = label(board==i)
        if n<=1:
            continue
        y,x = pins[i]
        home = parts[y-window[0].start,x-window[1].start]
        split = (board==i) & (parts!=home) & (masses[window]==masses[y,x])
        board[split] = -1
        gaps[window] |= split & ~mainland[window]
    # Grow one edge at a time. A nearest point across a strait is ineligible.
    while gaps.any():
        adjacent = cv2.dilate(owner,cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3)))
        take = gaps & (adjacent>=0)
        if not take.any():
            break
        owner[take] = adjacent[take]
        gaps[take] = False

    # Trim single-cell tips between named districts. A vote for the core
    # (-1) is valid only on the mainland, never along an unclaimed coast.
    edge = np.pad(np.where((owner<0) & ~mainland,-2,owner),1,constant_values=-2)
    pinned = set(pins)
    for y,x in zip(*np.where(owner>=0)):
        if (y,x) in pinned:
            continue
        a,b = edge[y+1,x],edge[y+1,x+2]
        c,d = edge[y,x+1],edge[y+2,x+1]
        vote = a if a==b and a in (c,d) else c if c==d and c in (a,b) else -2
        if vote>=0 or (vote==-1 and mainland[y,x]):
            edge[y+1,x+1] = owner[y,x] = vote


def intervals(mask):
    return np.flatnonzero(np.diff(np.r_[False,mask.ravel(),False])).tolist()


def districts(atlas, relief):
    # Player and observer render the same exclusive land claims.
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
    # Resolve every overlapping claim (including the Pyu and Funan ports)
    # on one board. A run is [first cell, exclusive end] on the relief grid.
    import re
    keys=list(by_id)
    owner=np.full((900,936),-1,dtype=np.int16)
    # The art alpha cuts out inland water. The routing relief distinguishes
    # inland water (bit 7) from open sea (zero), including at river mouths.
    terrain=np.frombuffer(zlib.decompress(relief),'u1').reshape(owner.shape)
    surface=terrain!=0
    pins=[]
    distance=np.full(owner.shape,np.inf)
    mask=np.zeros((1800,1872),'uint8')
    for i,k in enumerate(keys):
        # The satellite seats share the parent polygon.
        r=by_id[{'halin':'pyu','ksetra':'pyu','oceo':'funan'}.get(k,k)]
        pts=np.array(re.findall(r'(-?[\d.]+),(-?[\d.]+)',r['d']),float)
        mask.fill(0)
        cv2.fillPoly(mask,[np.rint(pts).astype('int32')],1)
        u,v=to_xy(by_id[k]['ll'])
        cells=mask[1::2,1::2] & surface
        pins.append((int(v//2),int(u//2)))
        assert surface[pins[-1]], k
        cells[pins[-1]]=1
        y,x=np.where(cells)
        delta=(2*x+1-u)**2+(2*y+1-v)**2
        take=delta<distance[y,x]
        owner[y[take],x[take]]=i
        distance[y[take],x[take]]=delta[take]
    core = mainland_relief(atlas,owner.shape)
    join_districts(owner,pins,core>0,surface)
    out={}
    for i,k in enumerate(keys):
        if owner[pins[i]]!=i or not np.any((owner==i)&(terrain<128)):
            raise ValueError('Invalid district for '+k)
        out[k]=intervals(owner==i)
    # Frontier districts start dry. The mainland already has projected costs,
    # but build_extent preserves dry city cells after sampling the coarser
    # grid. Encode both directions of change, never new territory.
    wet = (terrain>=128) & ((owner>=0) | ((core>0) & (core!=3)))
    dry = (core==3) & surface & (terrain<128)
    return out,intervals(wet),intervals(dry)


if __name__=='__main__':
    original=json.loads((ROOT/'map-geography.js').read_text().split('=',1)[1].rstrip(';\n'))
    coastlines,report=coast(original)
    places=sites()
    land=cv2.imread(str(ROOT/'assets/map-wide-land.png'),-1)[:,:,3]>127
    routes=atlas_routes(places,land)
    relief=(ROOT/'map-source/road-relief.zlib').read_bytes()
    claims,water,dry=districts(original,relief)
    chart=dict(coast=coastlines,sites={k:v[3:5] for k,v in places.items()},districts=claims,
               water=water,dry=dry,reliefSha256=sha256(relief).hexdigest())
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

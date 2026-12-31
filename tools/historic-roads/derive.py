"""Compile the trial roads on the installed EQC mask. No writes to the terrain."""
from pathlib import Path
from hashlib import sha256
from heapq import heappop, heappush
from math import dist, floor, ceil
import json
import runpy
import sys
import numpy as np
import rasterio
from scipy import ndimage
from shapely.geometry import LineString

sys.path[:0] = ['source','tools/shore']
from terrain import compact, ll, read

OUT=Path('docs/verification/historic-roads')
HYDRO=['docs/verification/'+name+'.tif' for name in ('map-554/water','map-564/guangxin','punjab/punjab','estuary/delta','river64/rivers')]
HEIGHT='build/m507/height.bin'
INPUTS=[*HYDRO,'game/map-gis-data.js',HEIGHT,
        *['build/m553/climate/wc2.1_10m_'+v+'.zip' for v in ('tavg','prec')],
        'docs/verification/map-554/world.gpkg']
gis=read('gis-data')
sites={k:v[0] for e in gis['dates'].values() for k,v in e['sites'].items()}
dem=np.memmap(HEIGHT,'<i2','r',shape=(4200,4368))
with rasterio.open(HYDRO[0]) as src:
    mask=src.read(1)
    for name in HYDRO[1:]:
        with rasterio.open(name) as region:
            y,x=src.index(*region.xy(0,0))
            mask[y:y+region.height,x:x+region.width]=region.read(1)

# Waypoints are estimates in lon/lat. The city pins, NOT a modern address,
# fix both ends. Keep the four approaches to the Qinling separate.
VIA={
 'baxi:hanzhong:land':[(106.16,31.65),(106.5,31.77),(106.75,31.85),(106.82,32.1),(106.84,32.36),(106.81,32.56),(106.9,32.74),(106.94,32.95)],
 'hanzhong:jingzhao:ziwu':[(107.33,33.16),(107.56,33.24),(107.84,33.23),(108.19,33.14),(108.36,33.36),(108.45,33.55),(108.65,33.76),(108.79,33.91),(108.89,34.05)],
 'hanzhong:jingzhao:tangluo':[(107.55,33.24),(107.68,33.46),(107.72,33.72),(107.95,33.92),(108.15,34.09),(108.21,34.17),(108.59,34.19)],
 'jingzhao:nanyang:wuguan':[(109.31,34.14),(109.55,33.98),(109.96,33.88),(110.33,33.68),(110.62,33.53),(111.04,33.45),(111.49,33.30),(111.86,33.18)],
 'henei:shangdang:baixing':[(113.56,35.41),(113.64,35.52),(113.54,35.64),(113.29,35.78),(113.13,36.04)],
 'fanyang:dai:puyin':[(115.49,39.35),(115.22,39.36),(114.7,39.36),(114.6,39.58)],
 'kuaiji:jianan:minyue':[(120.42,29.73),(120.03,29.28),(119.79,29.11),(119.15,28.94),(118.84,28.41),(118.53,28.08),(118.31,27.54),(118.23,27.10)],
 'guiyang:nanhai:qitian':[(112.92,25.47),(112.57,25.27),(112.8,25.04),(113.11,24.78),(113.36,24.48),(113.32,24.04),(113.17,23.60)],
 'hanjia:yuexi:maoniu':[(102.80,29.82),(102.62,29.53),(102.35,29.32),(102.25,28.88),(102.19,28.54),(102.27,28.18)],
 'qianwei:yuexi:anshang':[(103.74,29.58),(103.86,29.21),(103.56,28.84),(103.18,28.56),(102.96,28.32),(102.49,28.21)],
 'dunhuang:cheshi:xindao':[(93.86,40.36),(93.47,40.57),(93.32,41.27),(92.96,41.95),(92.41,42.32),(91.47,42.68),(90.51,42.86),(89.54,42.88)],
 'dunhuang:shanshan:nandao':[(94.03,40.02),(93.53,39.86),(92.89,39.65),(92.29,39.43),(91.76,39.30),(91.03,39.36),(90.33,39.24),(89.65,39.10),(88.98,39.06)],
}
def cell(p):
    return (floor((p[0]+312)*8),floor((p[1]+300)*8))

def xy(p):
    return [(p[0]+.5)/8-312,(p[1]+.5)/8-300]

def wet(p):
    x,y=cell(p)
    return int(mask[y,x]!=0)

def split(ps):
    """Use exact grid entry/exit fractions. Preserve islands, including tiny ones."""
    out=[]
    for a,b in zip(ps,ps[1:]):
        if a==b:
            continue
        cuts={0.,1.}
        for i,j in zip(a,b):
            for k in range(floor(min(i,j)*8)+1,ceil(max(i,j)*8)):
                cuts.add((k/8-i)/(j-i))
        def lerp(t):
            return [round(i+(j-i)*t,10) for i,j in zip(a,b)]
        cuts=sorted(cuts)
        for t,u in zip(cuts,cuts[1:]):
            if u-t<1e-9:
                continue
            medium=wet(lerp((t+u)/2))
            if not out or out[-1][0]!=medium:
                if out and out[-1][1][-1]!=lerp(t):
                    out[-1][1].append(lerp(t))
                out.append([medium,[lerp(t)]])
        out[-1][1].append(b)
    return out

def trace(a,b,water=False):
    """A* between successive landmarks, with dry approaches and short crossings."""
    start,end=cell(a),cell(b)
    pad=96 if water else 32
    x0,y0=[min(i,j)-pad for i,j in zip(start,end)]
    x1,y1=[max(i,j)+pad for i,j in zip(start,end)]
    wetmap=mask[y0:y1,x0:x1]!=0
    if water:
        cost=np.where(wetmap,1+2/(.2+ndimage.distance_transform_edt(wetmap)),np.inf)
    else:
        hs=np.maximum(0,dem[np.arange(y0,y1)[:,None]//4,np.arange(x0,x1)//4]).astype(float)
        rough=np.hypot(*np.gradient(ndimage.gaussian_filter(hs,3)))
        cost=np.where(wetmap,38.,1+rough/35+hs/8500+np.maximum(0,3-ndimage.distance_transform_edt(~wetmap))*.6)
        # At low zoom two very narrow bends become ambiguous in the
        # seasonal tiles. Seek a clearer crossing, never widen a river.
        for px,py in ((994.17,488.83),(576.99,302.74)):
            cx,cy=cell((px,py))
            if x0<=cx<x1 and y0<=cy<y1:
                near=(np.arange(x0,x1)-cx)**2+(np.arange(y0,y1)[:,None]-cy)**2<18**2
                cost[near & wetmap]=np.inf
    queue=[(0,0,start)]
    seen={start:0}
    parent={}
    moves=[(0,-1),(-1,0),(0,1),(1,0)]
    if not water:
        moves.extend([(1,1),(1,-1),(-1,-1),(-1,1)])
    while queue:
        _,d,p=heappop(queue)
        if d!=seen[p]:
            continue
        if p==end:
            points=[p]
            while p!=start:
                p=parent[p]
                points.append(p)
            ps=[a,*map(xy,points[-2:0:-1]),b]
            for tol in (.18,.08,.045,0):
                simple=list(map(list,LineString(ps).simplify(tol).coords))
                parts=split(simple)
                if not water and all(not t or dist(q[0],q[-1])>=.125 for t,q in parts):
                    return simple
                if water and all(t for t,_ in parts):
                    return simple
            if not water:
                return ps
            raise ValueError((a,b))
        for dx,dy in moves:
            x,y=p[0]+dx,p[1]+dy
            if not (x0<=x<x1 and y0<=y<y1):
                continue
            n=d+float(cost[y-y0,x-x0])*(1.41421356 if dx and dy else 1)
            q=(x,y)
            if n<seen.get(q,float('inf')):
                parent[q]=p
                seen[q]=n
                heappush(queue,(n+dist(q,end),n,q))
    raise ValueError(('disconnected',a,b))

def chain(ps,water=False):
    return [ps[0]]+[p for a,b in zip(ps,ps[1:]) for p in trace(a,b,water)[1:]]

def river():
    # Join the existing downstream Lujiang–Danyang lane. No second river
    # or parallel stroke at the mouth. Use the same bank/berth in Danyang.
    trunk=gis['paths']['968,502:1050,401'][1]
    join=min(range(len(trunk)),key=lambda i:dist(trunk[i],[1196,565]))
    cells=np.argwhere(mask[(547+300)*8:(554+300)*8,(1179+312)*8:(1187+312)*8])
    lake=min((xy((x+(1179+312)*8,y+(547+300)*8)) for y,x in cells.tolist()),key=lambda p:dist(p,sites['hefei']))
    access=split([*trace(sites['hefei'],lake)])
    assert len(access)==2 and access[0][0]==0 and access[1][0]==1,access
    bank=access[0][1][-1]
    berth=access[1][1][-1]
    ps=trace(berth,trunk[join],True)
    assert all(t for t,_ in split(ps))
    return dict(access=access[:1],bank=bank,berth=berth,pier=access[1][1],line=ps,join=join)

def main():
    paths={}
    for key,anchors in VIA.items():
        a,b,slug=key.split(':')
        middle=[[(x-72)*26,(50-y)*30] for x,y in anchors]
        assert all(city not in e['sites'] or e['sites'][city][0]==sites[city]
                   for e in gis['dates'].values() for city in (a,b))
        # A nominal town can fall in the water on this raster. Approach it
        # from dry land, never run a ferry to a wet waypoint and back.
        for i,p in enumerate(middle):
            if wet(p):
                x,y=cell(p)
                choices=(xy((u,v)) for u in range(x-40,x+41) for v in range(y-40,y+41)
                         if not mask[v-1:v+2,u-1:u+2].any())
                middle[i]=min(choices,key=lambda q:dist(q,p))
        parts=split(chain([sites[a],*middle,sites[b]]))
        assert all(not t or dist(q[0],q[-1])>.12 for t,q in parts),key
        assert not parts[0][0] and not parts[-1][0],key
        paths[key]=[a,b,parts,[]]
        print(key,len(parts)//2,flush=True)
    channel=river()
    build(paths,channel)

def build(paths,channel):
    lib=runpy.run_path('tools/terrain-fields/derive.py')
    blocks=dem.reshape(1050,4,1092,4)
    relief=(np.maximum(0,blocks.max(axis=(1,3))).astype(float)-np.maximum(0,blocks.min(axis=(1,3)))).ravel()
    _,heat,rain=lib['lib']['temperature_rain']()
    lib['samples'].__globals__.update(height=dem,relief=relief,heat=heat,rain=rain,water=lib['lib']['water_access']())
    survey={}
    def metrics(parts):
        km=round(lib['length'](parts),1)
        length=sum(dist(a,b) for _,ps in parts for a,b in zip(ps,ps[1:]))
        chord=dist(parts[0][1][0],parts[-1][1][-1])
        return [km,round(length,6),0,0,sum(t for t,_ in parts),round(chord,6)]
    for key,(a,b,parts,_) in paths.items():
        row=metrics(parts)
        r=dict(distance_km=row[0],special=key.endswith(('ziwu','tangluo','anshang','baixing','puyin','minyue','qitian')))
        samples=lib['samples'](r,parts)
        row[3]=max(t[3] for t in samples)
        survey[key]=[row,samples]
    trunk=gis['paths']['968,502:1050,401'][1][channel['join']:]
    access=metrics(channel['access'])
    wet=[metrics([[1,points]]) for points in [channel['line'],trunk]]
    docks={}
    for a,b,parts,pier in gis['roads']:
        if b=='danyang@1050,401':
            docks[str(parts[0][1][0][0])]=metrics(parts)
    channel['stop']='hefei@chaohu'
    payload=dict(roads=paths,ruxu=channel,realigned=['baxi:hanzhong:land','hanzhong:jingzhao:ziwu'])
    encoded=compact(payload)
    source=sha256(encoded.encode()).hexdigest()
    report=dict(sha256=source,inputs={p:sha256(Path(p).read_bytes()).hexdigest() for p in INPUTS},
        roads={k:dict(km=r[0],peak=r[3],crossings=r[4],segments=len(s)) for k,(r,s) in survey.items()},
        ruxu=dict(access=access,wet=wet,docks=docks))
    features=[]
    def feature(key,kind,points,seq):
        geometry=dict(type='LineString',coordinates=[[round(x/26+72,8),round(50-y/30,8)] for x,y in points])
        assert len(points)>=2
        features.append(dict(type='Feature',geometry=geometry,properties=dict(
            route=key,section=seq,kind=kind,source_sha256=source,
            from_ym=24607 if key.endswith(':maoniu') else None)))
    for key,(_,_,parts,_) in paths.items():
        for i,(w,ps) in enumerate(parts):
            kind='land' if not w else 'bridge' if dist(ps[0],ps[-1])<1.1 else 'ferry'
            feature(key,kind,ps,i)
    link='hefei:danyang:ruxu:river'
    feature(link,'land',channel['access'][0][1],0)
    feature(link,'pier',channel['pier'],1)
    feature(link,'river',channel['line'],2)
    feature(link,'shared_yangtze',trunk,3)
    (OUT/'corridors.geojson').write_text(compact(dict(type='FeatureCollection',features=features))+'\n')
    (OUT/'survey.json').write_text(json.dumps(report,indent=2)+'\n')
    Path('game/map-road-survey.js').write_text('// Derived by tools/historic-roads/derive.py\nglobalThis.HistoricSurvey='+encoded+';\n')
    Path('source/remake/historic_survey.py').write_text('"""Generated by tools/historic-roads/derive.py."""\n'
        +f'DIGEST={source!r}\nROADS={survey!r}\nRIVER={report["ruxu"]!r}\n')
    print(report['roads'],report['ruxu'])

if __name__=='__main__':
    main()

"""Add terminal approaches to the frozen 4.13 road sheets, in EQC pixels."""
import gzip
import json
from pathlib import Path
import sys

import cv2
import numpy as np
import rasterio
from rasterio.transform import from_origin
from scipy import ndimage as nd
from skimage.graph import MCP_Geometric

sys.path.insert(0,'tools/map-413')
from plan import geo, positions, profile, smooth, spans

build=Path('build/m414')
out=build/'public'
base=Path('build/m413/public')
out.mkdir(parents=True,exist_ok=True)
def read(path):
    return json.loads(path.read_text())

def spacing(y,n):
    lat=np.deg2rad(50-(y+(np.arange(n)+.5)/8)/30)
    w=np.sqrt(1-.00669438*np.sin(lat)**2)
    return np.column_stack([6378137*np.pi*np.cos(lat)/(180*208*w),
                            6378137*np.pi*.99330562/(180*240*w**3)])

def north():
    # Extra degree above D2-2. GLO-90 point posts start at the NW corner.
    tiles=[]
    for x in range(114,120):
        with rasterio.open(build/'raw'/f'Copernicus_DSM_COG_30_N40_00_E{x}_00_DEM.tif') as ds:
            assert ds.shape==(1200,1200) and ds.crs.to_epsg()==4326
            assert ds.transform.almost_equals(from_origin(x-.5/1200,41+.5/1200,1/1200,1/1200))
            z=ds.read(1,masked=True)
            assert np.isfinite(z).all() and not np.ma.is_masked(z)
            tiles.append(z.data)
    raw=np.hstack(tiles)
    raw[:-1]=(raw[:-1]+raw[1:])*.5
    raw[:,:-1]=(raw[:,:-1]+raw[:,1:])*.5
    z=cv2.resize(raw,(1248,240),interpolation=cv2.INTER_AREA)
    dx,dy=spacing(270,len(z)).T[:,:,None]
    gy,gx=np.gradient(nd.gaussian_filter(z,.85))
    slope=np.rad2deg(np.arctan(np.hypot(gx/dx,gy/dy)))
    gy,gx=np.gradient(z)
    u,v=gx/dx*3,gy/dy*3
    shade=np.clip(128+145*((.72+.52*u+.48*v)/np.sqrt(1+u*u+v*v)-.72),22,186)
    wet=np.fromfile(build/'north.raw','u1').reshape(240,1248)
    return np.rint(z).astype('<i2'),np.rint(slope*10).astype('<u2'),shade.astype('u1'),wet

def grid(data):
    key=data['key']
    raw=gzip.decompress((base/(key+'.bin')).read_bytes())
    n=data['width']*data['height']
    layers=[np.frombuffer(raw,dtype,n,i*n).reshape(-1,1248)
            for dtype,i in [('<i2',0),('<u2',2),('u1',4),('u1',5)]]
    if key=='d22':
        layers=[np.vstack(pair) for pair in zip(north(),layers)]
        data.update(origin=[1092,270],height=1440)
    packed=b''.join(a.tobytes() for a in layers)
    (out/(key+'.bin')).write_bytes(gzip.compress(packed,mtime=0))
    z,slope,_,wet=layers
    return z.astype(float),slope*.1,wet

def targets(data):
    if data['key']=='han':
        table=json.loads(Path('game/map-harbour-data.js').read_text().split('=',1)[1].strip().rstrip(';'))
        for key,roads in table['roads'].items():
            city=key.split('@')[0]
            if city in data['towns'] and isinstance(roads,dict):
                assert len(roads)==1
                yield key,next(iter(roads.values()))[-1],'river'
    else:
        p=next(loc.split() for cid,loc,_ in positions if cid=='yuyang')
        x,y,u,v=map(float,p)
        data['towns']['yuyang']=dict(id='yuyang',name='渔阳',xy=[x,y],display=[u,v],outside=True)
        for port in data['ports']:
            yield port['id'],port['path'][-1],'sea' if port['id'].startswith(('liaoxi@','beihai@')) else 'river'

def bank_cells(berth,city,wet,depth):
    # Truncate rays at their FIRST dry cell. No causeways along open water.
    angle=np.linspace(0,2*np.pi,180,endpoint=False)
    dirs=np.vstack([np.column_stack([np.cos(angle),np.sin(angle)]),
                    (city-berth)/np.linalg.norm(city-berth)])
    limit=depth[tuple(berth.astype(int)[::-1])]*1.6+1
    rays=berth+dirs[:,None]*np.arange(0,limit,.15)[None,:,None]
    x,y=rays.astype(int).transpose(2,0,1)
    dry=~wet[y.clip(0,len(wet)-1),x.clip(0,1247)].astype(bool)
    cells=set()
    for i in np.where(dry.any(axis=1))[0]:
        j=dry[i].argmax()
        r,c=y[i,j],x[i,j]
        if 0<=r<len(wet) and 0<=c<1248:
            cells.add((int(r),int(c)))
    # A raster shoreline can step in and out of the final straight leg.
    # Accept only a single continuous stretch of water from shore to berth.
    return [rc for rc in sorted(cells) if len(list(spans(
        np.array([berth,np.array(rc[::-1])+.5]),wet)))==1]

def plan_sheet(key):
    data=read(base/(key+'.json'))
    features=read(base/(key+'.geojson'))
    layers=features['features']
    ports=list(targets(data))
    z,slope,wet=grid(data)
    origin=np.array(data['origin'])
    metric=spacing(origin[1],len(z))
    pixel=lambda p:(np.asarray(p)-origin)*8
    world=lambda p:np.round(origin+np.asarray(p)/8,6).tolist()
    def add(kind,xy,**properties):
        layers.append(dict(type='Feature',properties=dict(kind=kind,**properties),geometry=dict(
            type='Point' if np.ndim(xy)==1 else 'LineString',coordinates=geo(xy))))
    if key=='d22':
        t=data['towns']['yuyang']
        add('city',t['xy'],id=t['id'],name=t['name'],outside=True)
    layers[:]=[f for f in layers if f['properties']['kind']!='port']
    bank=nd.distance_transform_edt(1-wet)
    depth=nd.distance_transform_edt(wet)
    relief=z-nd.gaussian_filter(z,5)
    cost=1+.14*slope+.014*slope**2+np.clip(relief/45,0,5)+2*np.exp(-bank/2)
    cost[bank<=1.45]+=4
    cost[wet>0]=14+depth[wet>0]*.5
    cost[depth>23]=np.inf
    if key=='d22':
        ocean=np.fromfile('build/m412/sea.raw','u1').reshape(-1,1248)
        cost[240:][ocean>0]=np.inf
    # Index once, including both directions. Eligible trunk vertices are
    # taken from the actual 4.13 lines, not a new fit to their old waypoints.
    trunks={}
    bridges={}
    used=np.zeros_like(wet,bool)
    for road in data['routes']:
        for c in road['crossings']:
            if c['kind']=='bridge':
                ends=tuple(sorted(tuple(q) for q in (c['points'][0],c['points'][-1])))
                bridges[ends]=road['id']
        xy=pixel(road['points'])
        used[tuple(xy.astype(int)[:,::-1].T)]=True
        for city,points in [(road['from'],xy),(road['to'],xy[::-1])]:
            trunks.setdefault(city,[]).append(points)
    cost[used]*=.53
    results=[]
    for pid,wharf,kind in ports:
        city=pid.split('@')[0]
        src=pixel(data['towns'][city]['xy'])
        berth=pixel(wharf)
        start=tuple(src.astype(int)[::-1])
        assert not wet[start] and wet[tuple(berth.astype(int)[::-1])]
        cells=bank_cells(berth,src,wet,depth)
        corners=np.array([start,*cells])
        lo=np.maximum(0,corners.min(0)-70)
        hi=np.minimum(wet.shape,corners.max(0)+71)
        field=cost[lo[0]:hi[0],lo[1]:hi[1]].copy()
        search=MCP_Geometric(field)
        goals=np.asarray(cells)-lo
        totals,_=search.find_costs([np.array(start)-lo],goals)
        scores=totals[tuple(goals.T)]+2.8*np.linalg.norm(np.asarray(cells)[:,::-1]+.5-berth,axis=1)
        i=int(scores.argmin())
        assert np.isfinite(scores[i]),pid
        path=[tuple(q) for q in (np.asarray(search.traceback(goals[i]))+lo)]
        # Snap the shared exit exactly to its original continuous geometry.
        prefix=src[None,:]
        cut=0
        index={p:i for i,p in enumerate(path)}
        for trunk in trunks.get(city,[]):
            for j,pt in enumerate(trunk):
                k=index.get(tuple(pt.astype(int)[::-1]))
                if k is None:
                    if j>cut+4:break
                    continue
                if k>cut and k<len(path)-2 and abs(k-j)<5:
                    cut=k
                    prefix=trunk[:j+1]
        rest=path[cut:]
        anchors={rest[0]:prefix[-1],rest[-1]:np.array(rest[-1][::-1])+.5}
        approach=smooth(rest,set(anchors),anchors,wet,bank) if len(rest)>1 else prefix[-1:]
        line=np.vstack([prefix[:-1],approach,berth])
        # Registered lane endpoints lie in water. Split the final wet
        # interval as a pier. Only earlier wet intervals are crossings.
        water=[s[::-1] for s in spans(line[::-1],wet)][::-1]
        pier=water.pop()
        land=np.vstack([line[:-1],pier[0]])
        points=world(np.vstack([land,pier[1:]]))
        r=dict(id=pid,kind=kind,access=True,**{'from':city,'to':pid},
               points=points,landing=world(pier[0]),pier=world(pier),crossings=[])
        r.update(profile(land,z,slope,metric))
        r['landKm']=r['km']
        r['totalKm']=profile(line,z,slope,metric)['km']
        r['sharedKm']=profile(prefix,z,slope,metric)['km'] if cut else 0
        r['shared']=world(prefix) if cut else []
        r['direct']=profile(np.linspace(src,pier[0],250),z,slope,metric)
        label=data['towns'][city]['name']
        if city=='qinghe':label+='西' if pid.endswith('863,224') else '东'
        r['name']=label+'港'
        for part in water:
            ends=tuple(sorted(tuple(q) for q in world(part[[0,-1]])))
            # The frozen trunk vertices have already been rounded to 6 decimals.
            link=next((road for pair,road in bridges.items()
                       if np.allclose(pair,ends,rtol=0,atol=.000002)),None)
            assert link, (pid,ends)
            r['crossings'].append(dict(kind='bridge',points=world(part),road=link))
        add('port',wharf,id=pid,name=r['name'],water=kind,city=city)
        add('port_road',world(land),id=pid,city=city,km=r['landKm'],shared_km=r['sharedKm'],
            bridges=[c['road'] for c in r['crossings']])
        add('pier',r['pier'],id=pid)
        results.append(r)
        print(pid,r['name'],'km',r['totalKm'],'road',r['landKm'],'shared',r['sharedKm'],
              'wet intervals',[round(float(np.linalg.norm(p[-1]-p[0])),1) for p in water])
    data['ports']=results
    for ext,obj in [('json',data),('geojson',features)]:
        (out/(key+'.'+ext)).write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')))

if __name__=='__main__':
    for key in ('han','d22'):plan_sheet(key)

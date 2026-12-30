"""Compile read-only GIS into survey segments and dry district field potential."""
from collections import Counter, defaultdict
from pathlib import Path
import csv, json, math, sys, runpy
import numpy as np
from remake.travel import kilometers

lib=runpy.run_path('tools/map-567/terrain.py')
load=lib['load']
gis=load('gis-data')
west=load('xiyu')
rim=load('rim-districts')['keys']
extras=load('india')['roads'] + load('silk-road')['roads']
out=Path('source/remake/terrain_tables.py')
doc=Path('docs/verification/terrain-fields')

def smooth(ps):
    points=[ps[0]]
    for b,c in zip(ps[1:],ps[2:]):
        a=points[-1]
        d=[(x+y)/2 for x,y in zip(b,c)]
        for i in range(1,17):
            t=i/16
            points.append([(1-t)**2*x+2*(1-t)*t*y+t*t*z for x,y,z in zip(a,b,d)])
    return points+[ps[-1]]

for name,kind,ps,_ in load('rim-data')['routes']:
    a,b=(rim[k] for k in name.split('-'))
    extras.append([a,b,[[0,smooth(ps)]],None])

def graph(date):
    chart=gis['dates'][date]
    arcs={}
    rows=west['liuzhong' if int(date)<west['cut'] else 'haitou']['roads']
    for a,b,lines,pier in rows+extras+[gis['roads'][i] for i in chart['roads']]:
        if pier or (a,b) in arcs:
            continue
        arcs[a,b]=[(wet,ps) for wet,ps in lines]
        arcs[b,a]=[(wet,ps[::-1]) for wet,ps in lines[::-1]]
    return chart['routes'],arcs
charts={date:graph(date) for date in gis['dates']}

def find(road,day):
    routes,arcs=charts[day]
    a,b=road['from'],road['to']
    keys=routes.get(road['id'].split('@')[0],[])
    if (a,b) in arcs:
        return arcs[a,b]
    path=[a,*road.get('via',[]),b]
    if a in keys and b in keys and keys.index(a)<keys.index(b):
        path=keys[keys.index(a):keys.index(b)+1]
    if all(pair in arcs for pair in zip(path,path[1:])):
        return [part for pair in zip(path,path[1:]) for part in arcs[pair]]

def ll(x,y):
    return (72+x/26,50-y/30)

def length(parts):
    return sum(kilometers(ll(*a),ll(*b)) for _,ps in parts for a,b in zip(ps,ps[1:]))

def matching(r):
    # A city founded later may have two dated alignments. Never borrow
    # a nearby town's profile. Require an identical measured arc length.
    first=r['year'].replace('-','')
    for day in dict.fromkeys([first,*charts]):
        parts=find(r,day)
        if parts and abs(length(parts)-r['distance_km'])<.2:
            return parts,day
    raise ValueError(r)

def landscape(h,relief,rain,water,heat,near,special):
    if special and relief>100 or relief>690:
        return 'gorge'
    if relief>=290 or h>3200:
        return 'mountain'
    if rain<125:
        return 'gobi' if relief>38 or h>1200 else 'desert'
    if rain<230 and h>580:
        return 'gobi'
    if water>.85 and relief<13 and rain>1050 and not near:
        return 'wetland'
    if relief>70 and rain>890 and heat>4.5:
        return 'forest'
    if relief>88:
        return 'hill'
    if rain<490 or heat<3.5:
        return 'steppe'
    if near and relief<65 or water>.68 and relief<45:
        return 'farm'
    return 'plain'

def samples(r,parts):
    # Integrate within each surveyed edge. Flatten neither curves nor junctions.
    data=[]
    for wet,ps in parts:
        for a,b in zip(ps,ps[1:]):
            distance=kilometers(ll(*a),ll(*b))
            if distance<=0:
                continue
            n=math.ceil(distance/2)
            for i in range(n):
                x,y=(v+(w-v)*(i+.5)/n for v,w in zip(a,b))
                j=int((y+300)/2)*1092+int((x+312)/2)
                z=max(0,int(height[int((y+300)*2),int((x+312)*2)]))
                data.append((distance/n,z,j,wet))
    total=sum(x[0] for x in data)
    walked=0
    last=0
    bands=[]
    for d,h,j,wet in data:
        near=min(walked,total-walked)<22
        land=landscape(h,relief[j],rain[j],water[j],heat[j],near,r.get('special'))
        if wet: # Keep the bank approach and fixed ferry charge separate.
            land='plain'
        grade=0 if land=='gorge' else 2 if land in ('farm','plain') and (near or rain[j]>=480) else 1
        bucket=int(walked/6)
        if not bands or bands[-1][:3]!=[land,grade,bucket]:
            bands.append([land,grade,bucket,0,0])
        bands[-1][3]+=d
        bands[-1][4]+=d*h
        walked+=d
    # Grades from smoothed elevations at successive interval centres.
    mids=[]; walked=0
    for _,_,_,km,zh in bands:
        mids.append((walked+km/2,zh/km))
        walked+=km
    result=[]; walked=0
    for i,(land,grade,_,km,zh) in enumerate(bands):
        walked+=km
        end=round(walked/total*r['distance_km']*1000)
        if end==last:continue
        x0,z0=mids[max(0,i-1)]
        x1,z1=mids[min(len(mids)-1,i+1)]
        slope=max(-140,min(140,round((z1-z0)/max(1,x1-x0))))
        result.append((land,grade,end-last,round(zh/km),slope))
        last=end
    assert last==round(r['distance_km']*1000)
    return result

def farmland():
    atlas=load('survey')
    shapes=[s[2] for s in atlas['shapes']]
    extra=dict(zhouhu=load('zhouhu')['runs'])
    for layer in ('india','silk-road'):
        extra.update({k:s[2] for k,s in load(layer)['shapes'].items()})
    shapes.extend(extra.values())
    land=np.ones(lib['CELLS'],dtype=bool)
    land[lib['raster'](atlas['wet'])]=False
    # Surface area of the 2/26 degree by 2/30 degree cells on a sphere.
    lat=np.radians(60-np.arange(1051)*2/30)
    km2=(6371**2 * math.radians(2/26) * (np.sin(lat[:-1])-np.sin(lat[1:])))
    area=np.repeat(km2,1092)
    potential=area*.28/(1+relief/130)*np.clip((rain+water*350)/680,.07,1)*np.clip(heat/6,.12,1)
    # Steppe and alpine pasture use a shorter growing season than tillage.
    # Leave rock, arid desert and inaccessible slopes out of grazing capacity.
    moisture = np.clip((rain+160*water-50)/320,0,1)
    grass = moisture*np.clip((heat+1.5)/4,.1,1)/(1+relief/520)
    grazing = area*.65*grass*np.clip((1450-rain)/600,.1,1)
    rows={}
    for i,runs in enumerate(shapes):
        idx=lib['raster'](runs)
        idx=idx[land[idx]]
        rows[i]=(round(area[idx].sum()),max(1,round(potential[idx].sum())),
                 max(1,round(grazing[idx].sum())), round(1000*np.average(grass[idx],weights=area[idx])))
    table={};changed={}
    with open('docs/verification/map-567/districts.tsv') as file:
        for row in csv.DictReader(file,delimiter='\t'):
            city,stamp=row['city'],int(row['opening'])
            surface,limit,pasture,forage=rows[int(row['shape'])]
            value=surface,limit,int(row['score']),pasture,forage
            if table.setdefault(city,value)!=value:
                changed.setdefault(stamp,{})[city]=value
    return table,changed

if __name__=='__main__':
    height=np.memmap('build/m507/height.bin','<i2','r',shape=(4200,4368))
    blocks=height.reshape(1050,4,1092,4)
    relief=(np.maximum(0,blocks.max(axis=(1,3))).astype(float)-np.maximum(0,blocks.min(axis=(1,3)))).ravel()
    _,heat,rain=lib['temperature_rain']()
    water=lib['water_access']()
    rows=json.loads(Path('build/terrain-fields/catalog.json').read_text())
    counts=Counter()
    with open(out,'w') as f, open(doc/'segments.tsv','w') as log:
        print('"""Generated from road vertices, DEM and agroclimate by tools/terrain-fields/derive.py."""',file=f)
        print('ROADS = {',file=f)
        print('id','metres','peak','geometry','samples','classes',sep='\t',file=log)
        for r in rows:
            parts,day=matching(r)
            profile=samples(r,parts)
            key=r['id'],round(1000*r['distance_km']),r.get('peak_m',0)
            print('    '+repr(key)+': '+repr(tuple(profile))+',',file=f)
            counts.update(p[0] for p in profile)
            print(*key,day,len(profile),len({p[0] for p in profile}),sep='\t',file=log)
        print('}',file=f)
        base,dated=farmland()
        print('FIELDS =',repr(base),file=f)
        print('DATED =',repr(dated),file=f)
        print(len(rows),len(base),counts)
    assert len(counts)==10

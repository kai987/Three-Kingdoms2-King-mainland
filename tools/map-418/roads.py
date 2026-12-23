"""Recover the land corridors omitted by the old 28-town clip, in the GIS only."""
from collections import defaultdict
from pathlib import Path
import json
import numpy as np
from scipy import ndimage as nd
from plan import trace,smooth,spans,profile,geo

def add_roads(d,z,slope,wet,metric,out):
    c=json.loads(Path('game/data/campaigns/208-10.json').read_text())
    origin=np.array([1092,270])
    def pixel(points):return (np.array(points)-origin)*8
    def eq(xy):return (np.asarray(xy)/8+origin).round(6).tolist()
    def inside(t):
        x,y=pixel(t['xy'])
        return 0<=x<wet.shape[1] and 0<=y<wet.shape[0]
    towns={k:t for k,t in d['towns'].items() if inside(t)}
    existing={t['id'] for t in d['trunks']}
    rows=[r for r in c['travel_routes'] if r['mode']=='land' and r['from'] in towns and r['to'] in towns and r['id'] not in existing]
    assert len(rows)==14 and len(towns)==33
    dates={}
    for k,t in towns.items():
        start=c['city_foundings'].get(k)
        if start and (start['year'],start['month'])>(208,10):
            dates[k]=[start['year'],start['month']]
            t['since']=dates[k]
            if k in c['city_retirements']:
                end=c['city_retirements'][k]
                t['until']=[end['year'],end['month']]
    bank=nd.distance_transform_edt(1-wet)
    depth=nd.distance_transform_edt(wet)
    sea=np.zeros_like(wet)
    sea[240:]=np.fromfile('build/m412/sea.raw','u1').reshape(-1,1248)
    relief=z-nd.gaussian_filter(z.astype(float),5)
    cost=1+.105*slope+.013*slope**2+np.clip(relief/48,0,5)+1.6*np.exp(-bank/3)
    cost[bank<=1.5]+=7
    cost[wet>0]=4.2+.17*depth[wet>0]
    cost[(sea>0)|(depth>23)]=np.inf
    pins={k:tuple(pixel(t['xy']).astype(int)[::-1]) for k,t in towns.items()}
    anchors={p:pixel(towns[k]['xy']) for k,p in pins.items()}
    assert all(not wet[p] for p in anchors)
    used=np.zeros_like(wet,bool)
    for road in d['trunks']:
        if road['from'] in towns and road['to'] in towns:
            used[tuple(pixel(road['points']).astype(int).T[::-1])]=True
    paths={}
    edges=defaultdict(set)
    def distance(r):return np.linalg.norm(np.subtract(pins[r['from']],pins[r['to']]))
    for r in sorted(rows,key=distance):
        field=cost
        # Distinguish the northern mountain pass from the lowland route.
        if r['id']=='yuyang:liaoxi:lulong:land':
            y,x=np.ogrid[:wet.shape[0],:wet.shape[1]]
            # Prefer a northern saddle near 118.9 E, tapering toward both termini.
            field=cost*(1+np.exp(-((x-808)/123)**2)*np.maximum(0,(y-90)/45)**2)
        path=trace(field,used,pins[r['from']],pins[r['to']],anchors)
        paths[r['id']]=path
        for p,q in zip(path,path[1:]):
            edges[p].add(q)
            edges[q].add(p)
    vertices={p for p in edges if len(edges[p])!=2}|set(anchors)
    for r in rows:
        key=r['id']
        line=smooth(paths[key],vertices,anchors,wet,bank)
        direct=np.linspace(line[0],line[-1],int(distance(r)*2)+1)
        item={k:r[k] for k in ('id','from','to')}
        item.update(profile(line,z,slope,metric),points=eq(line),direct=profile(direct,z,slope,metric),crossings=[],supplement=True)
        for city in [r['from'],r['to']]:
            if city in dates:
                item.update(since=dates[city],laterTown=city)
                if 'until' in towns[city]:item['until']=towns[city]['until']
        d['trunks'].append(item)

    # Keep named crossings and both surveyed approaches together. Do not infer
    # bridges from water width. Unmatched crossings are gaps in our evidence.
    sites={s['id']:s for s in d['studies']}
    roads={t['id']:t for t in d['trunks'] if t['from'] in towns and t['to'] in towns}
    def join(*parts):
        result=list(parts[0])
        for ps in parts[1:]:
            assert result[-1]==ps[0],(result[-1],ps[0])
            result.extend(ps[1:])
        return result
    def replace(key,ps,via):
        t=roads[key]
        assert ps[0]==towns[t['from']]['xy'] and ps[-1]==towns[t['to']]['xy']
        t.update(previous=t['points'],priorKm=t['km'],points=ps,via=via,**profile(pixel(ps),z,slope,metric))
    for name,key in [('baima','dongjun:wei:land'),('cangting','dongping:pingyuan:land')]:
        s=sites[name]
        a,b=s['links']
        first=roads[a['target']]['points'][:a['vertex']+1]
        last=roads[b['target']]['points'][b['vertex']:]
        ps=join(first,a['points'][::-1],s['ends'],b['points'],last)
        replace(key,ps,name)
        b['vertex']=ps.index(b['points'][-1])

    # Follow the surveyed Jinan access and pier to its berth. Continue across
    # water only to the opposite bank, then seek a dry join on the north road.
    port=sites['jinan']['new']
    pier=port['pier']
    start=pixel(pier[-1])
    direction=start-pixel(pier[0])
    direction/=np.linalg.norm(direction)
    for step in range(1,101):
        p=start+direction*step
        if not wet[tuple(p.astype(int)[::-1])]:break
    else:raise ValueError('no opposite bank')
    north=roads['pingyuan:leling:land']['points']
    j=int(np.argmin(np.linalg.norm(pixel(north)-p,axis=1)))
    source=tuple(p.astype(int)[::-1])
    goal=tuple(pixel(north[j]).astype(int)[::-1])
    ends={source:p,goal:pixel(north[j])}
    path=trace(np.where(wet,np.inf,cost),used,source,goal,ends)
    turnout=eq(smooth(path,set(ends),ends,wet,bank))
    turnout[-1]=north[j]
    access=join(port['road'],pier+[turnout[0]],turnout)
    for key,branch in [('jinan:leling:land',north[j:]),('jinan:pingyuan:land',north[j::-1])]:
        replace(key,join(access,branch),'jinan')

    features=[]
    for key,t in roads.items():
        via=t.get('via')
        def record(kind,ps,site=None):
            props=dict(kind=kind,road=key,site=site)
            if 'since' in t:props.update(since=t['since'],until=t.get('until'))
            features.append(dict(type='Feature',properties=props,geometry=dict(type='LineString',coordinates=geo(ps))))
        record('road',t['points'],via)
        t['surveySheet']='d22'
        t['crossings']=[]
        for piece in spans(pixel(t['points']),wet):
            ps=eq(piece)
            kind,site='pending',None
            if via=='jinan' and pier[-1] in ps:
                kind,site='proposed','jinan'
            if via in ('baima','cangting') and len(t['crossings'])==0:
                kind,site='ferry',via
            t['crossings'].append(dict(kind=kind,points=ps,site=site))
            record(kind,ps,site)
        if via or t.get('supplement'):
            print(key,'since',t.get('since','208-10'),'km',float(t['km']),'via',via,'water',[a['kind'] for a in t['crossings']])
    (out/'roads.geojson').write_text(json.dumps(dict(type='FeatureCollection',features=features),ensure_ascii=False,separators=(',',':')))

"""Compile dated canals and inter-estuary passages from existing leg IDs.

Run with PYTHONPATH=source:game. Do not duplicate lane shapes or per-scenario
catalogues. Distances use the existing canonical quotes, not screen pixels.
"""
import json
from heapq import heappush, heappop
from itertools import combinations
from math import ceil
from pathlib import Path
import sys

from remake.canals import WORKS, kind
from route_timing import coastal_days, kilometers
from maritime_network import NETWORK

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT/'data/campaigns/208-10.json').read_bytes())
OUTLETS = [*NETWORK['outlets'], 'nanhai', 'jiaozhi']
CITIES = DATA['city_coordinates']
RULES = DATA['travel_rules']


def estuaries():
    # Index both directions of every surveyed leg exactly once.
    graph, coordinates, access, controls = {}, {}, {}, {}
    known = set()
    for r in DATA['sea_routes']:
        a, b = r['from'], r['to']
        known.add(frozenset((a,b)))
        if not r.get('maritime'):
            continue
        parts, geo = r['draw'], r['geo']
        first = next(i for i,p in enumerate(parts) if p['mode']=='sea')
        last = first+len(geo)-2
        for i in range(first,last+1):
            u,v = (tuple(parts[i]['points'][j]) for j in (0,-1))
            graph.setdefault(u,{})[v] = (r,i,False)
            graph.setdefault(v,{})[u] = (r,i,True)
            coordinates[u], coordinates[v] = geo[i-first:i-first+2]
        for city, bank, port, ids, rev in (
            (a,r['banks'][0],parts[first]['points'][0],range(first),False),
            (b,r['banks'][1],parts[last]['points'][-1],range(len(parts)-1,last,-1),True)):
            access[city] = tuple(port),bank,[(r,i,rev) for i in ids]
            others = set(DATA['transit_control'].get(r['id'],[])[2:])
            controls.setdefault(city,others).intersection_update(others)
    # Some outlets have just one survey. Its far bank's territory is
    # irrelevant when calling elsewhere (e.g. Changli on the Liao).
    for city in OUTLETS:
        calls = [r for r in DATA['sea_routes'] if r.get('maritime') and city in (r['from'],r['to'])]
        if len(calls)==1:
            r = calls[0]
            other = r['to'] if r['from']==city else r['from']
            controls[city] -= controls[other]

    def chain(source, target):
        todo, seen = [(0,[source])], set()
        while todo:
            length, path = heappop(todo)
            u = path[-1]
            if u == target:
                return path
            if u in seen:
                continue
            seen.add(u)
            for v in graph[u]:
                if v not in seen:
                    heappush(todo,(length+kilometers(coordinates[u],coordinates[v]),path+[v]))
        raise ValueError((source,target))

    for a,b in combinations(OUTLETS,2):
        if frozenset((a,b)) in known:
            continue
        u,left,start = access[a]
        v,right,end = access[b]
        if u==v:
            # Two branches of the same Hai mouth meet above the sea.
            assert {a,b}=={'bohai','zhangwu'}
            continue
        path = chain(u,v)
        rows = [*start,*(graph[x][y] for x,y in zip(path,path[1:])),
                *((r,i,not rev) for r,i,rev in reversed(end))]
        parts, refs = [], []
        for r,i,rev in rows:
            pts = r['draw'][i]['points'][::-1 if rev else 1]
            parts.append(dict(r['timing_geometry']['parts'][i],start=pts[0],end=pts[-1]))
            refs.append([r['id'],i,rev])
        assert all(x['end']==y['start'] for x,y in zip(parts,parts[1:]))
        ident = f'{a}:{b}:sea'
        row = {'id':ident,'from':a,'to':b,'mode':'sea','terrain':'sea','maritime':True,
               'geo':[coordinates[n] for n in path], 'banks':[left,right],'discovery_candidate':False}
        land,sea,river,days = coastal_days(row,parts,[p['shape_ratio'] for p in parts],CITIES[a],CITIES[b],RULES)
        changes = sum(x['mode']!=y['mode'] for x,y in zip(parts,parts[1:]))
        row.update(distance_km=round(land+sea+river,1),land_km=land,sea_km=sea,
                   days=days+changes,bridge_days=0,transfer_days=changes)
        via = sorted((controls[a]|controls[b])-{a,b})
        yield row,refs,via


def river(key, a, b, name, course, via):
    # Independent canal segments use actual lon/lat as their drawing keys.
    # The chart registers them separately from legacy artwork coordinates.
    land = round((kilometers(CITIES[a],course[0])+kilometers(CITIES[b],course[-1]))*RULES['detours']['plain'],1)
    water = round(sum(kilometers(u,v) for u,v in zip(course,course[1:])),1)
    days = ceil(land/RULES['speeds']['plain'])+ceil(water/RULES['river_speeds']['xiang']['downstream'])
    reach = 'canal:'+key
    row = {'id':f'{a}:{b}:{key}:river','from':a,'to':b,'mode':'river','terrain':'river',
           'geo':[course[0],course[-1]],'canal':key,
           'river_segments':[dict(reach_id=reach,river_id=reach,name_tc=name,name_ja=name,
                                  downstream_from=a,speed_key='xiang',distance_km=water)],
           'draw':[dict(mode='land',points=[CITIES[a],course[0]]),
                   dict(mode='river',reach_id=reach,river_id=reach,points=course),
                   dict(mode='land',points=[course[-1],CITIES[b]])],
           'distance_km':round(land+water,1),'land_km':land,'sea_km':0,'river_km':water,
           'days':days+RULES['river_embark_days']+2,'bridge_days':0,'transfer_days':2}
    if key in WORKS:
        row['availability']={'from':list(WORKS[key].opens)}
    return row,list(via)


def compile_chart():
    works = {}
    canals = [river('hai','bohai','zhangwu','海河合流',
                    [[116.88,38.31],[117.03,38.55],[117.12,39.12],[116.89,38.91],[116.77,38.68]],())]
    for key,w in WORKS.items():
        a,b = w.route.split(':')
        works[kind(key)] = dict(name=w.name,start=w.start,opens=w.opens,months=w.months,
                                workers=w.workers,gold=w.gold,route=w.route,source=w.source,
                                scene='canal-'+w.scene,history=[w.note,w.japanese],course=w.course)
        if w.course:
            canals.append(river(key,a,b,w.name,[list(p) for p in w.course],w.via))
    routes = list(estuaries())
    lines = [[r['from'],r['to'],[p['points'] for p in r['draw']]] for r,_ in canals]
    def encode(obj):
        return json.dumps(obj,ensure_ascii=False,separators=(',',':'))
    return {
        ROOT/'map-canal-data.js': '// Generated by build_canals.py\nglobalThis.GameCanalData='+encode(works)+';\nglobalThis.GameCanalLines='+encode(lines)+';\n',
        ROOT.parent/'source/remake/estuary_data.py': '# Generated by game/build_canals.py. Leg references only.\nPASSAGES = (\n'+
            ''.join('    '+repr(r)+',\n' for r in routes)+')\nCANALS = (\n'+''.join('    '+repr(r)+',\n' for r in canals)+')\n',
    }


if __name__=='__main__':
    for path,body in compile_chart().items():
        if '--check' in sys.argv:
            if path.read_text()!=body:
                raise SystemExit('Stale '+path.name)
        else:
            path.write_text(body)
        print(path.name,len(body))

"""Measure the on-screen Xiaopei–Runan route, independent of travel time."""
from pathlib import Path
import json,sys,math,heapq
sys.path.insert(0,'docs/verification/map-320')
from near import graph

def measure(data):
    g=graph(data['trails'])
    goals=[data['markers'][k]['p'] for k in ('qiao','runan')]
    a,b=[min(g,key=lambda p:math.dist(p,q)) for q in goals]
    assert math.dist(a,goals[0])<=1.51 and math.dist(b,goals[1])<=1.51
    queue=[(0,a)]
    dist={a:0}
    while queue:
        length,p=heapq.heappop(queue)
        if p==b:return round(length,3)
        if length>dist[p]:continue
        for c,q in g[p]:
            total=length
            last=p
            for j in range(1,17):
                t=j/16
                point=tuple((1-t)**2*x+2*t*(1-t)*y+t*t*z for x,y,z in zip(p,c,q))
                total+=math.dist(last,point)
                last=point
            if total<dist.get(q,math.inf):
                dist[q]=total
                heapq.heappush(queue,(total,q))
    raise AssertionError('Disconnected')

b=Path('build/m323')
rows=json.loads((b/'accepted-ramps.json').read_bytes())
print('開局','原長','新長','入口','合併走廊','調整岔口',sep='\t')
assert len(rows)==90
for key,events in sorted(rows.items()):
    after=json.loads((b/sys.argv[1]/(key+'.json')).read_bytes())
    before=json.loads((b.parent/'m322/confirmed'/(key+'.json')).read_bytes())
    for field in before.keys()-{'trails','close'}:assert before[field]==after[field],(key,field)
    start,end=measure(before),measure(after)
    changes=[r for r in events if r['kind']=='approach']
    for name in ['qiao','liang','liaodong','taiyuan']:
        assert sum(e['name']==name for e in changes)==1,(key,name)
    join=next(r for r in changes if r['name']=='qiao')
    p=join['pair'][0]['a']
    assert math.dist(p,after['markers']['qiao']['p'])<1.51 and join['pair'][-1]['b'][1]>p[1]
    print(key,start,end,','.join(map(str,join['pair'][-1]['b'])),sum(e['kind']=='corridor' for e in events),sum(e['name']=='shared' for e in changes),sep='\t')
    assert end<start,(key,start,end)

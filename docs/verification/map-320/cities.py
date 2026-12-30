"""Read painted paths independently. No simulation vertex or landing counts as a city."""
import json
import math
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import networkx as nx
from scipy.spatial import cKDTree

from near import graph,root


def survey(data, final=False):
    # A path may pass underneath the castle between successive SVG vertices.
    adj = graph(data['trails'])
    net = nx.Graph((p, q) for p, arms in adj.items() for _, q in arms)
    names = list(data['markers'])
    goals = [data['markers'][k]['p'] for k in names]
    coords = list(adj)
    dist, nearest = cKDTree(coords).query(goals)
    group = {p: i for i, comp in enumerate(nx.connected_components(net)) for p in comp}
    castles = defaultdict(list)
    terminals = {}
    for k, target, d, index in zip(names, goals, dist, nearest):
        v = coords[index]
        if d > 1.51 and d < 6 and not final:
            for ctrl, q in adj[v]:
                for j in range(1, 33):
                    t = j/33
                    pt = tuple((1-t)**2*x+2*t*(1-t)*c+t*t*y for x,c,y in zip(v,ctrl,q))
                    d = min(d, math.dist(target,pt))
        if d <= 1.51:
            castles[group[v]].append(k)
            assert v not in terminals
            terminals[v] = k
    pairs = {p for towns in castles.values() for p in combinations(sorted(towns), 2)}
    unmatched = sorted(set(names)-{v for pair in pairs for v in pair})
    tips = [p for p, arms in adj.items() if len(arms)==1]
    gaps = cKDTree(goals).query(tips)[0]
    count = int(sum(gaps > 1.51))
    if final:
        # Attach a virtual exterior vertex. Every edge of a simple path
        # between two distinct castles must belong to this same block.
        net.add_edges_from(('root',v) for v in terminals)
        blocks = list(nx.biconnected_components(net))
        assert blocks and all('root' in block for block in blocks), (f.name, len(blocks))
        assert not count, (f.name, count, max(gaps))
    return pairs,unmatched,len(tips),count,round(float(max(gaps)),4)


folder = sys.argv[1] if len(sys.argv)>1 else 'current'
reports = json.loads((root/'accepted-ramps.json').read_bytes())
print('開局','可互通城對','城堡','無城際陸路','清理前端點','原懸空端','清理後端點','現懸空端','最大端距','合併近路','額外端點','失聯','新增',sep='\t')
assert len(reports)==90
for name in sorted(reports):
    f = root/folder/(name+'.json')
    data = json.loads(f.read_bytes())
    linked = json.loads((root/'linked'/f.name).read_bytes())
    for d in data['arrows']:
        i = data['roads'].index(d)
        assert data['trails'][i] == linked['trails'][i]
    before, exempt, old_tips, old_bad, _ = survey(linked)
    after, now, tips, bad, gap = survey(data, True)
    assert before == after and exempt == now, (f.name,exempt,now)
    bypass = [r for r in reports[name] if r['kind']=='bypass']
    assert all(r['via']<=min(36,r['length']*1.65) for r in bypass)
    print(name,len(before),len(data['markers']),','.join(exempt),old_tips,old_bad,tips,bad,gap,
          len(bypass),max(0,tips-old_tips),len(before-after),len(after-before),sep='\t')

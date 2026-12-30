"""Paired distance-to-shore profiles on the same 2.19/2.20 LAEA grid."""
from base64 import b64decode
import json
from pathlib import Path
import subprocess
import numpy as np
from scipy.ndimage import distance_transform_edt
from geographic_grid import forward
from geographic_routes import parse, endpoints, cells, resample

BASE = '3ce54c4dd74218933438e5db298c55dbd51a074e'
def decode(raw):
    return json.loads(raw.split('=',1)[1].strip(' ;\n'))


def paths(chart,keys):
    encoded = np.frombuffer(b64decode(chart['land']),dtype=np.uint8)
    land = np.repeat(encoded>>6, (encoded&63)+1).reshape(512,676)>0
    depth = distance_transform_edt(~land)
    stats = []
    for k in keys:
        a,b = k.split(':')
        line = np.asarray(chart['paths'].get(k) or chart['paths'][b+':'+a][::-1])
        z = depth[cells(line)]
        dx,dy = line[-1]-line[0]
        delta = line-line[0]
        bend = np.max(np.abs(delta[:,0]*dy-delta[:,1]*dx))/np.hypot(dx,dy) if dx or dy else None
        stats.append([k,len(line),round(float(z.mean()),3),int((z==0).sum()),
                      round(float(z.max()),3),round(float(bend),3) if bend is not None else None])
    return stats


def main():
    raw = json.loads(subprocess.check_output(['node','game/build_map_bridges.cjs','--atlas-paths']))
    keys = sorted({endpoints(parse(d)) for d,mode in raw['modes'].items() if mode=='sea'})
    atlas = decode(Path('game/map-geography.js').read_text())
    old = decode(subprocess.check_output(['git','show',BASE+':game/map-geography.js'],text=True))
    results = {}
    for name,chart in [('baseline',old),('candidate',atlas)]:
        rows = paths(chart,keys)
        # Keep both directions in raw, but weight each physical pair only once.
        distinct = {tuple(sorted(r[0].split(':'))):r for r in rows if r[5] is not None}
        results[name] = dict(legs=len(rows),distinct=len(distinct),coincident=[r[0] for r in rows if r[5] is None],
                             shore_cells=float(np.mean([r[2] for r in distinct.values()])),
                             land_hits=sum(r[3] for r in rows),straight=sum(r[5]<.25 for r in distinct.values()),raw=rows)
    assert results['candidate']['coincident']==results['baseline']['coincident']
    assert results['candidate']['land_hits']==0
    assert results['candidate']['shore_cells']<results['baseline']['shore_cells']
    stations = {
        'han':('421 439:475 444:556 453:605 455:710 426:845 525',
               [[107,33],[109.03,32.72],[110.82,32.83],[111.48,32.57],[112.15,32.02],[112.57,31.17],[114.28,30.56]]),
        'huai':('816 432:904 386:945 381:996 379:1069 359',
                [[115.44,32.42],[116.78,32.6],[117.18,32.94],[117.4,32.95],[118.5,33.02],[118.99,33.52],[119.23,33.71]])}
    for name,(route,points) in stations.items():
        nodes = route.split(':')
        for edition,chart in [('baseline',old),('candidate',atlas)]:
            line = np.vstack([resample(np.array(chart['paths'].get(a+':'+b) or chart['paths'][b+':'+a][::-1]),.25)
                              for a,b in zip(nodes,nodes[1:])])
            offsets = np.linalg.norm(line[:,None]-forward(points),axis=2)
            results[edition][name] = np.round(offsets.min(axis=0)/atlas['projection']['units'],2).tolist()
            if edition=='candidate':
                assert np.all(np.diff(offsets.argmin(axis=0))>0)
                assert max(results[edition][name])<3
    print(json.dumps(results,indent=2))


if __name__=='__main__':
    main()

"""Locate and distinguish the atlas void from a broken road. No new frontier."""
from pathlib import Path
import json
import numpy as np
import shapely as sh
from remake.world_campaign import OWNERS, ROUTES

atlas=json.loads(Path('game/map-survey.js').read_text().split('=',1)[1].strip(';\n'))
arcs=[np.array(x).reshape(-1,2)/32 for x in atlas['arcs']]
def shape(i):
    area=sh.Polygon()
    for ring in atlas['shapes'][i][0]:
        points=np.concatenate([arcs[abs(ref)-1][::1 if ref>0 else -1] for ref in ring])
        area=area.symmetric_difference(sh.Polygon(points))
    return area
edition=atlas['dates']['20810']
districts={k:shape(i) for k,i in edition.items()}
holding={k:v for k,v in districts.items() if OWNERS.get(k)=='realm_taxila'}
merged=sh.union_all(list(holding.values()))
west,east=[next(a for a in sh.get_parts(merged) if a.intersects(holding[key])) for key in ('taxila','mathura')]
line=sh.shortest_line(west,east)
print('districts',len(holding),'gap',line.length)
ends=list(line.coords)
print('endpoints in projection',ends)
print('endpoints E,N',[(72+x/26,50-y/30) for x,y in ends])
crossed=[k for k,v in districts.items() if line.intersection(v).length>1e-6]
print('other territory in interval',crossed)
assert not crossed and abs(line.length-42.630773)<1e-5
roads=[r for r in ROUTES if set(r[:2])=={'taxila','mathura'}]
print('registered link',roads)
assert len(roads)==1 and roads[0][2]=='plain'

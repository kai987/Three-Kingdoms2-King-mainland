"""Reopen the GIS as delivered. Check it independently against the game register."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sqlite3
import fiona
import numpy as np
import rasterio
from rasterio import features
from rasterio.windows import from_bounds
import shapely as sh
from relief import archive, dates, output, source, client

package = output/'survey.gpkg'
view = json.loads(client.read_text().split('GameMapSurvey=')[1].strip(';\n'))
arcs = [np.array(v).reshape(-1,2)/32 for v in view['arcs']]

def projected(g):
    return sh.transform(sh.geometry.shape(g), lambda pts: np.round((pts-[72,50])*[26,-30],8))

def longest(polys):
    maximum = 0
    for p in polys.geoms:
        d = np.diff(np.array(p.exterior.coords), axis=0)
        step = np.where(np.abs(d)<.0001,0,np.sign(d))
        groups = np.flatnonzero(np.r_[True,np.any(step[1:]!=step[:-1],axis=1)])
        length = np.abs(np.add.reduceat(d,groups,axis=0))
        maximum = max(maximum, np.max(length[length.min(axis=1)<.0001],initial=0))
    return round(float(maximum),4)

with fiona.open(package,layer='district_shapes') as layer:
    shapes = {}
    for feature in layer:
        m = feature.properties
        g = projected(feature.geometry)
        v = m['version']
        rings, area, runs = view['shapes'][v]
        assert area == m['land_km2'] and g.is_valid and area>0
        def path(r):
            return np.concatenate([(arcs[i-1] if i>0 else arcs[-i-1][::-1])[:-1] for i in r])
        official = [np.asarray(r.coords)[:-1] for p in g.geoms for r in [p.exterior,*p.interiors]]
        assert len(official) == len(rings) and all(np.array_equal(path(r),p) for r,p in zip(rings,official))
        shapes[v] = (m['site'],g)

rows = ['epoch\tsites\tinterfaces\touter\tcomponents\twater_holes\tlegacy_hinterland\tluoyang_axis_before\tluoyang_axis_after']
checked = {}
def hole_kind(p, src, legacy):
    poly=sh.Polygon(p)
    if poly.wkb in checked:
        return checked[poly.wkb]
    if poly.area>500:
        assert not legacy.contains(poly.representative_point())
        kind='hinterland'
    else:
        q=sh.transform(poly,lambda a:a/[26,-30]+[72,50])
        win=from_bounds(*q.bounds,src.transform).round_offsets().round_lengths()
        a=src.read(1,window=win)
        mask=features.rasterize([q],out_shape=a.shape,transform=src.window_transform(win))
        assert a[mask>0].mean()>=.5,poly.bounds
        kind='water'
    checked[poly.wkb]=kind
    return kind

with sqlite3.connect(package) as db, rasterio.open(source/'water.tif') as src:
    assert db.execute('pragma integrity_check').fetchone()[0]=='ok'
    assert db.execute('select count(*) from district_index').fetchone()[0]==6310
    for epoch, sites in dates.items():
        faces, uses = {}, defaultdict(list)
        for site,parent,v,x,y in db.execute('select site,parent,version,x,y from district_index where epoch=?',(epoch,)):
            assert sites[site] == (parent,x,y) and view['dates'][str(epoch)][site] == v
            name,g=shapes[v]
            assert site==name and g.contains(sh.Point(x,y)),(name,x,y)
            faces[name]=g
            for ring in view['shapes'][v][0]:
                for a in ring:
                    uses[abs(a)].append((site,np.sign(a)))
        assert faces.keys()==sites.keys()
        assert sh.coverage_is_valid(list(faces.values()))
        assert all(len(e)==1 or (len(e)==2 and e[0][0]!=e[1][0] and e[0][1]==-e[1][1]) for e in uses.values())
        merged=sh.union_all(list(faces.values()))
        assert abs(merged.area-sum(g.area for g in faces.values()))<.0001
        assert merged.is_valid,sh.is_valid_reason(merged)
        holes=[p for part in merged.geoms for p in part.interiors]
        # Every interior hole must have existed as unallocated territory before.
        # Water explicitly removed during shoreline clipping is checked separately.
        if len(rows)==1:
            legacy=sh.union_all([projected(archive[i]) for i,_,_ in sites.values()],grid_size=.001)
        counts=Counter(hole_kind(p,src,legacy) for p in holes)
        assert counts['hinterland']==1
        for site,g in faces.items():
            if len(g.geoms)<2:
                continue
            _,x,y=sites[site]
            for part in g.geoms:
                if part.contains(sh.Point(x,y)):
                    continue
                # A detached island can be surrounded by water but not
                # stranded within another district on the same land mass.
                for neighbour,other in faces.items():
                    if neighbour!=site and part.intersects(other):
                        assert part.intersection(other).length==0, (epoch,site,neighbour,part.area)
        before=longest(projected(archive[sites['henan'][0]]))
        after=longest(faces['henan'])
        assert after < before*.5,(epoch,before,after)
        n=Counter(map(len,uses.values()))
        rows.append('\t'.join(map(str,[epoch,len(faces),n[2],n[1],len(merged.geoms),counts['water'],counts['hinterland'],before,after])))
(output/'topology.tsv').write_text('\n'.join(rows)+'\n')
routes=json.loads(Path('game/map-gis-data.js').read_text().split('GameGISData=')[1].strip(';\n'))['paths']
segments=defaultdict(list)
with fiona.open(package,layer='lane_media') as layer:
    for f in layer:
        m=f.properties
        segments[m['section']].append((m['part'],m['media'],projected(f.geometry)))
assert routes.keys()==segments.keys()
errors=[]
for k,(mode,p,event) in routes.items():
    chunks=sorted(segments[k])
    assert np.allclose(chunks[0][2].coords[0],p[0]) and np.allclose(chunks[-1][2].coords[-1],p[-1])
    cut=view['mouths'].get(k)
    if len(chunks)==2:
        end,i,x,y=cut
        assert chunks[end][1]=='river' and chunks[1-end][1]==mode
        assert chunks[0][2].coords[-1]==chunks[1][2].coords[0]
        assert np.allclose(chunks[0][2].coords[-1],(x,y),atol=1e-7,rtol=0)
        assert i==len(chunks[0][2].coords)-1
    else:
        assert chunks[0][1]==('river' if cut else mode)
    merged=sh.LineString([q for _,_,line in chunks for q in line.coords])
    assert merged.hausdorff_distance(sh.LineString(p))<.000001
    errors.append(abs(merged.length-sh.LineString(p).length))
assert max(errors)<.001
print('GIS versions',len(shapes),'openings',len(rows)-1,'districts',sum(map(len,dates.values())))
print('GIS routes',len(segments),'max length error',max(errors))
print(rows[0],rows[1],sep='\n')

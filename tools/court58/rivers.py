"""Fit wet junctions on signed shared boundaries, leaving shore and navigation data intact."""
from collections import defaultdict
import json
from pathlib import Path
import sys
import numpy as np
import shapely as sh
from shapely.ops import substring

sys.path.insert(0, 'tools/shore')
from terrain import compact, read, water
from contacts import registered, matches
from ink import river_strokes

out = Path('docs/verification/court58')
atlas, gis = map(read, ('survey', 'gis-data'))
edition = registered(junctions=False)
before = {str(i): np.array(edition['arcs'].get(str(i), v)).reshape(-1,2)/32
          for i,v in enumerate(atlas['arcs'],1)}
before.update({k:np.array(v).reshape(-1,2)/32 for k,v in edition['arcs'].items()})
after = before.copy()
lines = {}
for key,(kind,points,*_) in gis['paths'].items():
    gate = atlas['mouths'].get(key)
    if gate and len(gate)>1:
        end,j,*p = gate
        points = [p]+points[j:] if end else points[:j]+[p]
    elif not gate and kind!='river':
        continue
    lines[key] = sh.LineString(points)
names = list(lines)
tree = sh.STRtree(list(lines.values()))
shared, exterior = set(), set()
shapes = {i:edition['shapes'].get(str(i), row)[0] for i,row in enumerate(atlas['shapes'])}
for sites in atlas['dates'].values():
    refs = [v for idx in sites.values() for ring in shapes[idx] for v in ring]
    signs = set(refs)
    for v in signs:
        (shared if -v in signs else exterior).add(str(abs(v)))
wet = water(-312,-300,2184,2100)

def afloat(pts):
    x,y = np.floor((pts+[312,300])*8).astype(int).T
    return wet[y,x]>0

def fit(key, pt):
    lane = lines[key]
    return np.array(lane.interpolate(lane.project(sh.Point(pt))).coords[0])

def put(key, *parts):
    coords = np.rint(np.vstack(parts)*32)/32
    coords = coords[np.r_[True,(np.diff(coords,axis=0)!=0).any(axis=1)]]
    assert len(coords)>1 and sh.LineString(coords).is_simple,key
    after[str(key)] = coords

def relocate(point, dest, omit=()):
    # Keep transverse feeders in place beyond a short wet approach. Moving a
    # remote dry vertex would transfer land to a neighbouring district.
    def approach(p):
        delta = p[1]-p[0]
        return p[0] + delta*min(1,.25/np.linalg.norm(delta))
    for k,p in list(after.items()):
        if k in omit or k in {'328','329','331','332','363','364','935','936'}: continue
        if np.array_equal(p[0],point):
            put(k,dest,approach(p),p[1:])
        elif np.array_equal(p[-1],point):
            put(k,p[:-1],approach(p[::-1]),dest)

# The Sui junction and both periods of the Huai use the same trunk between
# navigable forks. Do not follow the out-and-back spur to the anchorage.
sui, upper, lower, west = '875,347:1006,354','1006,354:1031,375','1031,375:996,379','945,381:996,379'
a = fit(sui,before['331'][-1])
relocate(before['331'][-1],a)
for k,n in [('331',12),('332',42)]:
    put(k,before[k][:n+1],a)
fork = np.array(lines[upper].coords[-2])
junction = np.array(lines[lower].coords[2])
bend = np.array(lines[lower].coords[-2])
exit_point = fit(west,before['935'][0])
relocate(before['364'][0],fork)
relocate(before['364'][-1],junction)
relocate(before['935'][0],exit_point)
put(328,before['328'][:18],fork)
# The near-parallel eastern branch does not physically meet the western one
# at the upper confluence. Retain the short transverse connection.
east = '996,379:1101,359'
put(329,before['329'][:7],fit(east,fork),fork)
trunk = np.array(lines[lower].coords[2:-1])
put(364,fork,junction)
put(363,trunk,before['363'][13:])
put(936,fork,trunk,exit_point)
put(935,exit_point,before['935'][4:])

# Find other paired tails that stopped short on the SAME reach. Only snap
# opposite station directions and fully wet paths; do not snap river crossings.
oldink = river_strokes(edition)
tips = defaultdict(list)
for k,runs in oldink.items():
    if after[k] is not before[k] or k not in shared or k in exterior:
        continue
    for rev,run in ((False,runs[0]), (True,runs[-1])):
        i = run[1] if rev else run[0]
        p = before[k]
        tip = p[-1 if rev else 0]
        if np.linalg.norm(tip-p[i])<3:
            for name in run[2]:
                tips[tuple(tip),name].append((k,i,rev))
log = []
witness = defaultdict(list)
for row in matches():
    course = substring(sh.LineString(gis['paths'][row['channel']][1]),float(row['first']),float(row['last']))
    witness[row['arc']].extend(sh.points(list(course.coords)))
for (tip,name),group in sorted(tips.items()):
    if len(group)<2:
        continue
    lane = lines[name]
    end = lane.project(sh.Point(tip))
    t = np.array([lane.project(sh.Point(before[k][i])) for k,i,rev in group])
    reason = 'same-direction'
    if min(t)<end<max(t):
        q = fit(name,tip)
        reason = 'junction-too-far'
        if np.linalg.norm(q-tip)<.9 and all(np.linalg.norm(before[k][i]-tip)>.03 for k,i,rev in group):
            paths = [(k,i,rev,np.array(substring(lane,s,end).coords)) for (k,i,rev),s in zip(group,t)]
            joined = [k for k,p in before.items() if any(np.array_equal(v,tip) for v in (p[0],p[-1]))]
            reason = 'protected-or-dry'
            if tip in {(1185.5,380), (1140,463.5)}:
                reason = 'self-intersection-81' if tip[0]==1185.5 else 'dry-cell-11-82'
            elif not set(joined)&exterior and all(afloat(sh.get_coordinates(sh.segmentize(sh.LineString(piece),.08))).all()
                    and sh.hausdorff_distance(sh.LineString(piece), sh.LineString(before[k][i:] if rev else before[k][:i+1]))<.9
                    for k,i,rev,piece in paths):
                saved = after.copy()
                try:
                    relocate(tip,q,[k for k,i,rev in group])
                    for k,i,rev,piece in paths:
                        piece[0] = before[k][i]
                        if rev:
                            put(k,saved[k][:len(saved[k])-len(before[k])+i],piece)
                        else:
                            put(k,piece[::-1],saved[k][i+1:])
                        shape = sh.LineString(after[k])
                        assert all(shape.distance(pt)<=1/32 for pt in witness[k])
                    reason = 'joined'
                except AssertionError:
                    after = saved
                    reason = 'turnback-or-existing-contact'
    log.append([name,*tip,','.join(k for k,i,r in group),reason])

changed = {k:(p*32).astype(int).flatten().tolist() for k,p in after.items() if not np.array_equal(p,before[k])}
edition['arcs'].update(changed)
for k in changed:
    edition['curves'].pop(k,None)
ink = river_strokes(edition)
for k in ('363','364','936'):
    assert ink[k][0][0]==0 and all(a[1]==b[0] for a,b in zip(ink[k],ink[k][1:])),(k,ink[k])
print(len(shared),len(changed),len(ink),sum(x[-1]=="joined" for x in log))
for k in ('331','332','363','364','935','936'):
    print(k,ink[k])
for row in matches():
    key = row['channel']
    reach = substring(sh.LineString(gis['paths'][key][1]),float(row['first']),float(row['last']))
    drift = max(sh.LineString(after[row['arc']]).distance(sh.Point(p)) for p in reach.coords)
    assert drift<=1/32,(row,drift)

def polygon(idx,src):
    rings=[]
    for ring in shapes[idx]:
        parts=[src[str(abs(v))][::1 if v>0 else -1] for v in ring]
        assert all(np.array_equal(p[-1],q[0]) for p,q in zip(parts,parts[1:]+parts[:1])),idx
        rings.append(sh.Polygon(np.vstack(parts)))
    shape=sh.symmetric_difference_all(rings) if len(rings)>1 else rings[0]
    assert shape.is_valid,(idx,sh.is_valid_reason(shape))
    return shape

# Reject any gap or overlap and verify that only water area was reassigned.
touched={i for i,rs in shapes.items() if any(str(abs(v)) in changed for r in rs for v in r)}
old,new=[{i:polygon(i,src) for i in touched} for src in (before,after)]
for i in touched:
    for piece in sh.get_parts(old[i].symmetric_difference(new[i])):
        x,y,r,b=piece.bounds
        xx,yy=np.meshgrid(np.arange(np.floor(x*8),np.ceil(r*8))/8+.0625,np.arange(np.floor(y*8),np.ceil(b*8))/8+.0625)
        pts=np.stack([xx,yy],axis=-1)[sh.contains_xy(piece,xx,yy)]
        assert not len(pts) or afloat(pts).all(),i
epochs = []
for year,sites in atlas['dates'].items():
    ids = sorted(set(sites.values())&touched)
    for k,i in sites.items():
        if i in touched:
            assert new[i].contains(sh.Point(gis['dates'][year]['sites'][k][0])),(year,k)
    orig,now=[sh.union_all([src[i] for i in ids]) for src in (old,new)]
    gap=orig.symmetric_difference(now).area
    overlap=abs(sum(new[i].area for i in ids)-now.area)
    assert gap<1e-6 and overlap<1e-6,(year,gap,overlap)
    epochs.append((year,len(ids),gap,overlap))
for name, rows in [('tails',log),('topology',epochs)]:
    (out/(name+'.tsv')).write_text(''.join('\t'.join(map(str,row))+'\n' for row in rows))
(out/'junctions.json').write_text(compact(changed)+'\n')
edition.update(riverStrokes=ink,service=json.loads(Path('docs/verification/shore/passage.json').read_text()))
Path('game/map-shores.js').write_text('// Dated interfaces including tools/court58/rivers.py.\nglobalThis.GameShores='+compact(edition)+';\n')

"""Generalise strokes only. The authoritative area, wet track and access keys stay intact."""
import csv
import json
import subprocess
import sys
from collections import defaultdict
from math import ceil, dist
from pathlib import Path

import numpy as np
import rasterio
import shapely as sh
from scipy.ndimage import label
from scipy.spatial import cKDTree
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

out = Path('build/m559/atlas')
out.mkdir(parents=True, exist_ok=True)
def read(name):
    return json.loads(Path(f'game/map-{name}.js').read_text().split('=', 1)[1].strip(';\n'))

atlas, gis, zhou = map(read, ('survey','gis-data','zhouhu'))
gis['paths'][zhou['trip']['id']] = zhou['path']
gis['ports'][zhou['port']] = zhou['pier']
with rasterio.open('docs/verification/map-554/water.tif') as src:
    water = src.read(1)
origin = np.array([312,300])
assert water.shape == (16800,17472)
def samples(a):
    x, y = np.floor((np.asarray(a)+origin)*8).astype(int).T
    return water[y,x]

def table(name, rows):
    with (out/name).open('w') as fp:
        csv.writer(fp, delimiter='\t', lineterminator='\n').writerows(rows)

# A ring may be split into several arcs even if it touches another ring only at one
# vertex. Never suppress an administrative interface or a seat. Preserve all fills.
def rings():
    arcs = [np.array(c).reshape(-1,2)/32 for c in atlas['arcs']]
    shared, seen = set(), {}
    for epoch, edition in atlas['dates'].items():
        uses = set()
        for site, ix in edition.items():
            for ring in atlas['shapes'][ix][0]:
                for ref in ring:
                    if abs(ref) in uses:
                        shared.add(abs(ref))
                    uses.add(abs(ref))
                seen.setdefault(tuple(ring), set()).add(site)
    seats = np.array([r[0] for d in gis['dates'].values() for r in d['sites'].values()]+[zhou['site'][0]])
    seats = sh.points(np.unique(seats,axis=0))
    def district(key):
        i=atlas['dates']['20810'][key]
        return sh.union_all([sh.Polygon(np.concatenate([arcs[abs(a)-1][::1 if a>0 else -1]
                             for a in ring])) for ring in atlas['shapes'][i][0]])
    print('208 Taxila–Mathura gap (map units)',round(district('taxila').distance(district('mathura')),6))
    parts, small = [], set()
    for ring, sites in seen.items():
        line = np.concatenate([arcs[abs(a)-1][::1 if a>0 else -1] for a in ring])
        poly = sh.Polygon(line)
        if poly.area > 20 or not shared.isdisjoint(map(abs,ring)):
            continue
        lo = np.floor((np.array(poly.bounds[:2])+origin)*8).astype(int)
        hi = np.ceil((np.array(poly.bounds[2:])+origin)*8).astype(int)
        xy = np.mgrid[lo[0]:hi[0],lo[1]:hi[1]].reshape(2,-1).T
        xy = (xy+.5)/8-origin
        cells = samples(xy[sh.contains_xy(poly,*xy.T)])
        dry = int(np.sum(cells==0))
        quiet = (poly.area<=6.25 or dry<.05*len(cells)) and not sh.intersects(poly,seats).any()
        if quiet:
            small.update(map(abs,ring))
        parts.append([','.join(sorted(sites)),','.join(map(str,ring)),round(poly.area,4),dry,len(cells),int(quiet)])
    # Several districts can jointly surround a tiny unassigned water pocket.
    # Test the union's outer linework in every distinct dated layout too.
    lines={j+1:sh.LineString(a) for j,a in enumerate(arcs)}
    indices=sorted(lines)
    trees=sh.STRtree(list(lines.values()))
    holes=set()
    for versions in sorted(set(tuple(sorted(d.values())) for d in atlas['dates'].values())):
        runs=defaultdict(int)
        for i in versions:
            for ring in atlas['shapes'][i][0]:
                for ref in ring:
                    runs[abs(ref)]+=1
        faces=sh.get_parts(sh.polygonize([lines[j] for j,n in runs.items() if n==1]))
        for face in faces:
            for hole in face.interiors:
                polygon=sh.Polygon(hole)
                if polygon.area>20 or sh.intersects(polygon,seats).any():
                    continue
                group=tuple(sorted(indices[j] for j in trees.query(hole,predicate='covers')
                                   if runs.get(indices[j])==1))
                if not group or set(group)<=small or not shared.isdisjoint(group):
                    continue
                if abs(sum(lines[j].length for j in group)-hole.length)>1e-6:
                    continue
                holes.add(group)
                small.update(group)
    table('pockets.tsv',[['edge_ids']]+[[','.join(map(str,g))] for g in sorted(holes)])
    print('extra multi-district shore pockets',len(holes))
    assert {452,764,768}<=small
    assert small.isdisjoint(shared) and {34,35,450}.issubset(small)
    table('rings.tsv',[['districts','arcs','area','dry','samples','subtle']]+parts)
    print('shore rings reviewed',len(parts),'thin islands or slivers',sum(row[-1] for row in parts),'arcs',len(small))
    return sorted(small)

def islands():
    # The original release can still be rebuilt against 5.54. For the live
    # port audit load the newer bank revisions at their own raster offsets.
    ports = gis['ports']
    mask = water
    if '--installed' in sys.argv:
        current = json.loads(subprocess.check_output(['node','tools/bohai66/chart.cjs']))
        ports = {**ports, **current['ports']}
        mask = water.copy()
        with rasterio.open('docs/verification/map-554/water.tif') as src:
            for name in ('map-564/guangxin','punjab/punjab','estuary/delta','river64/rivers'):
                with rasterio.open(f'docs/verification/{name}.tif') as tile:
                    i,j = src.index(*tile.xy(0,0))
                    mask[i:i+tile.height,j:j+tile.width] = tile.read(1)
    rows, patches = [], {}
    for key,(bank,berth,types) in ports.items():
        if 'canal' in types:
            continue
        x,y = np.floor((np.array(bank)+origin)*8).astype(int)
        if mask[y,x] and '--installed' in sys.argv:
            # A landing on an exact grid line belongs to both adjacent
            # closed cells. Follow the dry access, never snap the berth.
            road = next(p for a,b,p,q in current['roads'] if b==key)
            before,end = road[-1][1][-2:]
            assert end==bank
            x,y = np.floor((np.nextafter(np.array(end)+origin,np.array(before)+origin))*8).astype(int)
        land = mask[y-64:y+65,x-64:x+65]==0
        u,v = np.floor((np.array(berth)+origin)*8).astype(int)
        assert land[64,64] and mask[v,u],key
        labels,_ = label(land)
        j,i = np.where(labels==labels[64,64])
        bounded = min(i.min(),j.min())>0 and max(i.max(),j.max())<128
        rows.append([key,*bank,len(i) if bounded else 'extends',int(bounded and len(i)<=128)])
        if bounded and len(i)<=128 and ('sea' in types or 'explore' in types):
            # Trace the exact coastline on the 1/8-unit water field, without
            # enlarging the island or reclassifying its ferry as a road.
            blocks = sh.box((i+x-64)/8-312,(j+y-64)/8-300,(i+x-63)/8-312,(j+y-63)/8-300)
            poly = sh.union_all(blocks).simplify(0)
            assert poly.geom_type=='Polygon' and not poly.interiors
            patches[key] = list(poly.exterior.coords)
    table('harbours.tsv',[['key','x','y','dry_cells_in_129_window','tiny']]+rows)
    print('non-canal ports',len(rows),'small islands',list(patches))
    return patches

def marine():
    for name,(kind,p,*_) in sorted(gis['paths'].items(),key=lambda item:item[1][0]=='explore'):
        if kind not in ('sea','explore'):
            continue
        cut=atlas['mouths'].get(name)
        if cut:
            if len(cut)==1:
                continue
            end,i,x,y=cut
            p=p[:i]+[[x,y]] if end else [[x,y]]+p[i:]
        yield name,kind,p

def dense(points):
    # Include original vertices, so a short turn at a quay cannot be cut off.
    sizes=np.linalg.norm(np.diff(points,axis=0),axis=1)
    ends=np.r_[0,sizes.cumsum()]
    t=np.unique(np.r_[ends,np.arange(.4,ends[-1]-.0001,.4)])
    return np.column_stack([np.interp(t,ends,col) for col in np.asarray(points).T]),t

def wet_link(a,b):
    return dist(a,b)<1e-7 or samples(np.linspace(a,b,ceil(dist(a,b)*32)+1)).all()

def shipping():
    nodes, index, edges, tracks = [], {}, {}, {}
    def node(pt):
        key=tuple(pt)
        if key not in index:
            index[key]=len(nodes)
            nodes.append(key)
        return index[key]
    # Process public lines before optional discoveries. Find long subpaths on
    # the already surveyed network, never just endpoints on opposite shores.
    rows=[]
    for name,kind,p in marine():
        xy,t=dense(p)
        first,last=node(p[0]),node(p[-1])
        segments=[]
        if edges:
            pts=np.array(nodes)
            tree=cKDTree(pts)
            delta,nearest=tree.query(xy)
            a,b=np.array(list(edges)).T
            graph=csr_matrix((list(edges.values()),(a,b)),shape=(len(pts),len(pts)))
            def match(i,j):
                if t[j]-t[i]<3.5:
                    return
                while j>i and not wet_link(xy[max(i-1,0)],pts[nearest[i]]):
                    i+=1
                while j>i and not wet_link(pts[nearest[j]],xy[min(j+1,len(xy)-1)]):
                    j-=1
                if t[j]-t[i]<3.5:
                    return
                start,finish=nearest[i],nearest[j]
                length=t[j]-t[i]
                ds,prev=dijkstra(graph,directed=False,indices=start,limit=1.16*length,return_predecessors=True)
                if .84*length<=ds[finish]<np.inf:
                    path=[int(finish)]
                    while path[-1]!=start:
                        path.append(int(prev[path[-1]]))
                    path.reverse()
                    if (cKDTree(xy[i:j+1]).query(pts[path])[0].max()<=1.15 and
                            cKDTree(pts[path]).query(xy[i:j+1])[0].max()<=1.15):
                        segments.append((i,j,path))
                        return
                if length>9:
                    mid=(i+j)//2
                    match(i,mid)
                    match(mid+1,j)
            close=delta<=1.02
            changes=np.flatnonzero(np.diff(np.r_[False,close,False]))
            for lo,hi in changes.reshape(-1,2):
                match(lo,hi-1)
        path=[first]
        cursor=1
        for i,j,part in segments:
            if i<cursor-1 or (i==cursor and not wet_link(nodes[path[-1]],nodes[part[0]])):
                continue
            path.extend(node(q) for q in xy[cursor:i])
            path.extend(part)
            cursor=j+1
        path.extend(node(q) for q in xy[cursor:-1])
        path.append(last)
        # Snapping successive spans can re-enter the same junction. Erase
        # the whole detour before indexing, even across several short edges.
        sequence, positions=[],{}
        for v in path:
            if v in positions:
                while sequence[-1]!=v:
                    del positions[sequence.pop()]
            else:
                positions[v]=len(sequence)
                sequence.append(v)
        assert (sequence[0],sequence[-1])==(first,last)
        tracks[name]=sequence
        for a,b in zip(sequence,sequence[1:]):
            edges[min(a,b),max(a,b)]=dist(nodes[a],nodes[b])
        rows.append([name,kind,round(t[-1],4),round(sum(dist(nodes[a],nodes[b]) for a,b in zip(sequence,sequence[1:])),4)])
    # Collapse degree-two runs once. Signed references preserve orientation.
    adj=defaultdict(set)
    for a,b in edges:
        adj[a].add(b)
        adj[b].add(a)
    cuts={n for n,links in adj.items() if len(links)!=2}
    cuts.update(n for path in tracks.values() for n in (path[0],path[-1]))
    strokes,ids,refs=[],{},{}
    for name,path in tracks.items():
        indices=[i for i,n in enumerate(path) if n in cuts]
        refs[name]=[]
        for i,j in zip(indices,indices[1:]):
            key=tuple(path[i:j+1])
            if key not in ids:
                line=sh.LineString([nodes[v] for v in key]).simplify(.000001)
                strokes.append(list(line.coords))
                ids[key]=len(strokes)
                ids[key[::-1]]=-len(strokes)
            refs[name].append(ids[key])
    table('strokes.tsv',[['key','media','original','drawn','signed_chains']]+[row+[','.join(map(str,refs[row[0]]))] for row in rows])
    def used(k):return set(map(abs,refs[k]))
    def length(keys):return sum(sh.LineString(strokes[k-1]).length for k in keys)
    overlap=used('dunxun:ksetra:sea')&used('anuradhapura:dunxun:sea')
    print('marine sections',len(refs),'unique strokes',len(strokes),'display length',round(length(range(1,len(strokes)+1)),2),'Myanmar shared',round(length(overlap),2))
    assert length(overlap)>150
    return strokes,refs

small=rings()
islets=islands()
lanes,refs=shipping()
payload=dict(quiet=small,islets=islets,lanes=lanes,refs=refs)
(out/'map-coasts.js').write_text('// Derived display geometry from tools/map-559/coast.py\nglobalThis.GameCoasts='+json.dumps(payload,separators=(',',':'))+';\n')

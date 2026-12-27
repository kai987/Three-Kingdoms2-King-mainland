"""Match parallel wet runs of shared borders to individual sailing reaches."""
from collections import Counter
from itertools import groupby
from math import ceil, floor

import numpy as np
import shapely as sh
from shapely.ops import substring

from terrain import water


def align(atlas, lanes, arcs, changed, skipped, replace, line):
    # Never align across a river junction, an unopened canal or a branch to
    # a different berth. A perpendicular crossing has no sustained station gain.
    channels = {}
    for key,(mode,points,*_) in lanes.items():
        cut = atlas['mouths'].get(key)
        if cut and len(cut)>1:
            end,j,*gate = cut
            points = ([gate]+points[j:]) if end else (points[:j]+[gate])
        elif not cut and mode!='river':
            continue
        channels[key] = sh.LineString(points)
    names = list(channels)
    tree = sh.STRtree(list(channels.values()))
    shared = set()
    neighbours = {}
    for rings,_,_ in atlas['shapes']:
        peers = {abs(a) for ring in rings for a in ring if abs(a) not in skipped}
        for i in peers:
            neighbours.setdefault(i,set()).update(peers-{i})
    for edition in atlas['dates'].values():
        counts = Counter(abs(a) for i in edition.values() for r in atlas['shapes'][i][0] for a in r)
        shared.update(i for i,n in counts.items() if n==2)
    report = []
    for i in sorted(shared.difference(changed, skipped)):
        border = sh.LineString(arcs[i])
        if border.length < 5 or not tree.query(border,predicate='dwithin',distance=3).size:
            continue
        x,y,r,b = border.bounds
        x,y = floor(x)-4,floor(y)-4
        wet = water(x,y,ceil(r-x)+5,ceil(b-y)+5)

        def within(pts):
            cols,rows = np.floor((sh.get_coordinates(pts)-[x,y])*8).astype(int).T
            return wet[rows,cols]>0

        def uninterrupted(samples, reach):
            locations = sh.line_locate_point(reach,samples)
            start = sh.get_coordinates(samples)
            end = sh.get_coordinates(sh.line_interpolate_point(reach,locations))
            between = start[:,None,:]+(end-start)[:,None,:]*np.linspace(0,1,32)[None,:,None]
            return within(sh.points(between.reshape(-1,2))).all()

        def combine(parts):
            cursor = 0
            segments = []
            for first,last,stretch in parts:
                if not segments or first-cursor > .65:
                    segments.append(substring(border,cursor,first-.3).coords)
                segments.append(stretch.coords)
                cursor = last+.3
            segments.append(substring(border,cursor,border.length).coords)
            return sh.LineString(line(*segments))

        stations = np.linspace(0,border.length,ceil(border.length*3)+1)
        points = sh.line_interpolate_point(border,stations)
        nearest = tree.nearest(points)
        distance = sh.distance(points,tree.geometries[nearest])
        keys = np.where(within(points)&(distance<3),nearest,-1)
        chunks = []
        for k, positions in groupby(range(len(keys)),key=keys.__getitem__):
            indices = list(positions)
            if k<0 or len(indices)<16:
                continue
            reach = tree.geometries[k]
            # Keep the nodes shared with all adjacent arcs fixed.
            a,b = indices[0],indices[-1]
            a = max(a, min(8,2+int(distance[a]*3)))
            b = min(b, len(stations)-min(8,3+int(distance[b]*3)))
            entry,exit = stations[a],stations[b]
            t,u = reach.project(points[a]),reach.project(points[b])
            reason = 'matched'
            span = exit-entry
            if not .7*span <= abs(t-u) <= 1.35*span:
                reason = 'crossing-or-spur'
            else:
                course = substring(reach,t,u)
                proposed = sh.LineString(line(course.coords))
                test = sh.line_interpolate_point(proposed,np.arange(0,proposed.length,.1))
                if not within(test).all():
                    reason = 'unmatched-water'
                elif sh.hausdorff_distance(proposed,substring(border,entry,exit)) > 3:
                    reason = 'different-bend'
                elif not uninterrupted(points[indices], reach):
                    reason = 'intervening-land'
                else:
                    # Taper into the channel within the wet run. Reject the
                    # individual branch if it would cross an adjacent edge.
                    merged = combine([*chunks,(entry,exit,proposed)])
                    if not merged.is_simple:
                        reason = 'turnback'
                    elif any(not merged.relate_pattern(sh.LineString(arcs[j]),'F********') for j in neighbours[i]):
                        reason = 'adjacent-intersection'
                    else:
                        chunks.append((entry,exit,proposed))
            report.append([i,names[k],round(entry,6),round(exit,6),round(t,6),round(u,6),reason])
        if chunks:
            replace(i,combine(chunks).coords)
    return report

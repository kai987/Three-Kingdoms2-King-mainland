"""Register only complete segments of surveyed interfaces on navigable river reaches."""
from itertools import groupby
import numpy as np
import shapely as sh

from terrain import read


def river_strokes(edition):
    mouths = read('survey')['mouths']
    rivers = {}
    for key,(mode,points,*_) in read('gis-data')['paths'].items():
        gate = mouths.get(key)
        if gate and len(gate)>1:
            end,j,*point = gate
            points = [point]+points[j:] if end else points[:j]+[point]
        elif not gate and mode!='river':
            continue
        rivers[key] = sh.LineString(points).buffer(1/32)
    tree = sh.STRtree(list(rivers.values()))
    names = list(rivers)
    strokes = {}
    # Changed survey arcs are the unsmoothed 1/32-unit polylines. Only an
    # entire edge inside a single reach's rounding tolerance can share ink.
    for index,coords in edition['arcs'].items():
        pts = np.asarray(coords).reshape(-1,2)/32
        edges = sh.linestrings(np.stack([pts[:-1],pts[1:]],axis=1))
        # Multiple services can share a trunk. Keep every matching key so
        # enabling just one of them still suppresses the extra border.
        slots = [[] for _ in edges]
        for i,j in sorted(zip(*tree.query(edges,predicate='covered_by'))):
            slots[i].append(names[j])
        runs = []
        for keys,items in groupby(range(len(slots)),key=slots.__getitem__):
            if keys:
                span = list(items)
                runs.append([span[0],span[-1]+1,keys])
        if runs:
            strokes[index] = runs
    return strokes

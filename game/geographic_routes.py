"""Re-register historic routes on a projected land mask, offline only."""
from heapq import heappop, heappush
from math import hypot
import re

import numpy as np
from scipy.interpolate import RBFInterpolator
from scipy.ndimage import distance_transform_edt, label
from scipy.spatial import cKDTree
from build_regional_relief import TIES
from geographic_grid import forward


def key(point):
    return ' '.join(str(int(v)) if int(v)==v else str(v) for v in point)


def endpoints(line):
    return key(line[0])+':'+key(line[-1])


def parse(piece):
    # Sample quadratic bends before registering their vertices.
    pts = []
    for command,values in re.findall(r'([MLQ])([^MLQ]+)',piece):
        a = list(map(float,values.split()))
        if command=='Q':
            start = np.asarray(pts[-1])
            for t in (.25,.5,.75):
                pts.append((1-t)**2*start+2*t*(1-t)*np.array(a[:2])+t*t*np.array(a[2:]))
        pts.append(a[-2:])
    return np.asarray(pts)


def simplify(p,tol=.45):
    if len(p)<3:
        return p
    d = p[-1]-p[0]
    projected = p[0]+np.clip((p-p[0])@d/max(d@d,1e-10),0,1)[:,None]*d
    length = np.linalg.norm(p-projected,axis=1)
    i = length.argmax()
    if length[i]<=tol:
        return p[[0,-1]]
    return np.vstack([simplify(p[:i+1],tol)[:-1],simplify(p[i:],tol)])


def resample(points,spacing=.5):
    pts = np.asarray(points)
    arclength = np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
    t = np.unique(np.r_[np.arange(0,arclength[-1],spacing),arclength])
    return np.column_stack([np.interp(t,arclength,k) for k in pts.T])


def cells(line):
    return tuple((resample(line,.25)[:,::-1]//2).astype(int).T)


def stroke(mask,line,width):
    # Fill every visited cell and widen larger rivers about their centrelines.
    pts = resample(line,.55)
    y,x = (pts[:,::-1]//2).astype(int).T
    h,w = mask.shape
    for dx,dy in ((0,0),(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(1,-1),(-1,1),(1,1)):
        u,v = x+dx,y+dy
        valid = (u>=0)&(u<w)&(v>=0)&(v<h)
        if dx or dy:
            valid &= ((2*u+1-pts[:,0])**2+(2*v+1-pts[:,1])**2 <= (width/2)**2)
        mask[v[valid],u[valid]] = True


class Registration:
    """Fit inherited freehand vertices only. Known survey points use direct projection."""
    def __init__(self,config,data,catalog,network,ports):
        ties = {(x,y):(lon,lat) for x,y,lon,lat in TIES+config['controls']}
        self.cities = {k:forward(catalog['city_coordinates'][k]) for k,_ in data['cities']}
        for k,pt in data['cities']:
            ties[tuple(pt)] = catalog['city_coordinates'][k]
        self.ports = {}
        for name,node in network['nodes'].items():
            pt = tuple(ports.get(name,node['position']))
            ties[pt] = node['geo']
            self.ports[pt] = forward(node['geo'])
        # The historic raster control must not move with a relocated quay.
        # sea_nodes() still registers the actual sailing and road endpoints.
        for name,lonlat in {**config['harbours'], **config['mouths'],
                            **config.get('registrationHarbours', {})}.items():
            ties[tuple(map(int,name.split()))] = lonlat
        self.fit = RBFInterpolator(np.asarray(list(ties)),forward(list(ties.values())),smoothing=380)
        self.fixed = {}

    def line(self,source):
        pts = np.asarray(source)
        out = self.fit(pts)
        # Interpolate the residual gradually down the stroke, so the line
        # reaches both registered junctions even for displaced old anchors.
        a,b = (self.fixed.get(tuple(p),q) for p,q in zip(pts[[0,-1]],out[[0,-1]]))
        length = np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
        t = (length/max(length[-1],1e-8))[:,None]
        offset = (1-t)*(a-out[0])+t*(b-out[-1])
        return out+offset


def sea_mask(land):
    labels,count = label(~land)
    sizes = np.bincount(labels.ravel())
    return labels==(1+sizes[1:].argmax())


def sea_nodes(config,marine,lines,sea,land):
    nodes = {(2*(x//2)+1,2*(y//2)+1):geo[:2] for x,y,*geo in marine['nodes'].values()}
    for raw,name in [((1079,329),'shoal'),((1087,355),'jiangsu'),((1103,387),'banks'),
                     ((1143,405),'delta'),((1063,683),'quanzhou')]:
        nodes[raw] = marine['nodes'][name][2:4]
    # Keep the Xuwen–Hainan passage within the Qiongzhou Strait.
    nodes.update({(753,835):[112.53,21.46],(619,865):[110.72,20.24],(565,871):[109.84,20.15]})
    shore = sea & (distance_transform_edt(sea)<=1)
    water_points = np.argwhere(sea)[:,::-1]*2+1
    wet = cKDTree(water_points)
    # Terminal cells lie on a grid face, on the water side of a quay.
    continents,_ = label(land)
    face_groups = {}
    main = np.bincount(continents.ravel())[1:].argmax()+1
    islands = {'567 921':[110.1,19.2],'1141 697':[120.97,23.75],'1127 923':[121.2,17]}
    groups = {name:continents[tuple((forward(p)[::-1]//2).astype(int))] for name,p in islands.items()}
    for y,x in np.argwhere(shore):
        for dx,dy in [(0,1),(1,0),(0,-1),(-1,0)]:
            if 0<=y+dy<sea.shape[0] and 0<=x+dx<sea.shape[1] and land[y+dy,x+dx]:
                faces = face_groups.setdefault(continents[y+dy,x+dx],[])
                faces.append([2*x+1+.98*dx,2*y+1+.98*dy])
    trees = {g:cKDTree(face_groups[g]) for g in set(groups.values())|{main}}
    registered = {}
    for point in sorted({tuple(p) for line in lines for p in (line[0],line[-1])}):
        tag = key(point)
        if tag in config['harbours'] or tag in config['mouths']:
            coord = (config['harbours']|config['mouths'])[tag]
            tree = trees[groups.get(tag,main)]
            registered[point] = tree.data[tree.query(forward(coord))[1]]
        else:
            registered[point] = water_points[wet.query(forward(nodes[point]))[1]]
    return registered


def route(start,end,allowed,penalty):
    """Eight-way shortest path with blocked corner cuts and exact dock connections."""
    height,width = allowed.shape
    def cell(pt):
        return tuple((np.asarray(pt)//2).astype(int))
    def mid(p):
        return (2*p[0]+1,2*p[1]+1)
    a,b = cell(start),cell(end)
    frontier = [(0,0,a)]
    dist = {a:0}
    parent = {}
    while frontier:
        _,g,u = heappop(frontier)
        if g>dist[u]:
            continue
        if u==b:
            break
        x,y = u
        for i,j in [(1,0),(0,1),(-1,0),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]:
            c,d = x+i,y+j
            if not (0<=c<width and 0<=d<height and allowed[d,c]):
                continue
            if i*j and not (allowed[d,x] and allowed[y,c]):
                continue
            cost = g+hypot(i,j)*(1+penalty[d,c])
            if cost<dist.get((c,d),float('inf')):
                dist[c,d] = cost
                parent[c,d] = u
                heappush(frontier,(cost+hypot(c-b[0],d-b[1]),cost,(c,d)))
    if b not in dist:
        raise ValueError(f'No access {start} -> {end}')
    back = [mid(b)]
    while b!=a:
        b = parent[b]
        back.append(mid(b))
    points = np.array([start,*back[::-1],end])
    for tol in (2.3,1.3,.7,.35,0):
        candidate = simplify(points,tol) if tol else points
        if allowed[cells(candidate)].all():
            return candidate
    raise ValueError(f'Invalid connection {start} -> {end}')


def approaches(raw,line,land,sea_nodes,terrain,water):
    # End a port road at the same surveyed quay as its sea leg. The final
    # fraction of a cell may be under water, never a road through open sea.
    path = line.copy()
    for i in (0,-1):
        if tuple(raw[i]) in sea_nodes:
            point = path[i]
            center = np.floor(point/2)*2+1
            path[i] = point+(point-center)*.15
    rows,cols = cells(path)
    wet = water[rows,cols]
    # Long roads drawn along a river should follow the bank, not turn
    # into a string of bridge planks. Preserve the original pass or valley
    # by penalising distance from this road within its local search area.
    across = np.diff(np.flatnonzero(np.r_[True,~wet,True])).max()
    if not land[rows,cols].all() or across>32:
        y0,x0 = max(0,rows.min()-14),max(0,cols.min()-14)
        region = np.s_[y0:rows.max()+15,x0:cols.max()+15]
        offset = np.array([x0,y0])*2
        away = np.ones_like(land[region])
        away[rows-y0,cols-x0] = False
        cost = terrain[region]+distance_transform_edt(away)*.42
        path = route(path[0]-offset,path[-1]-offset,land[region],cost)+offset
    # The first step is normal to the shoreline, including when the road
    # approaches at a very shallow angle. No segment can cut through a bay.
    if tuple(raw[0]) in sea_nodes:
        path = np.vstack([line[0],path])
    if tuple(raw[-1]) in sea_nodes:
        path = np.vstack([path,line[-1]])
    return path

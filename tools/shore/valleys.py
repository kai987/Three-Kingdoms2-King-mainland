"""Two inferred Han districts. Build AFTER shore alignment, before registration.
Run with PYTHONPATH=build/han-autonomy/gis:build/border-75:tools/map-558
(or equivalent GIS packages). The archived 5.56 atlas remains read-only.
"""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import json
import sys
import cv2
import numpy as np
import shapely as sh

from contacts import REPORT
from ink import river_strokes
from terrain import OUT, compact, ll, read, water
sys.path.insert(0,'tools/map-558')
import curves


def geometry(edition, atlas, index):
    def arc(n):
        raw = edition['arcs'].get(str(abs(n)))
        if raw is None:
            raw = atlas['arcs'][abs(n)-1]
        return (np.array(raw).reshape(-1,2)/32)[::1 if n>0 else -1]
    rings = edition['shapes'].get(str(index),atlas['shapes'][index])[0]
    ring, = rings
    lines = [arc(n) for n in ring]
    assert all(np.array_equal(a[-1],b[0]) for a,b in zip(lines,lines[1:]+lines[:1])),index
    poly = sh.Polygon(np.vstack(lines))
    assert poly.is_valid,(index,sh.is_valid_reason(poly))
    return poly


def changes(before, after, old):
    # Only resample the transferred dry ground. Keep the exact existing area
    # convention and the 2-unit title grid outside of this window.
    delta = before.symmetric_difference(after)
    if delta.is_empty:
        return old[1:]
    x,y = np.floor(delta.bounds[:2]).astype(int)
    r,b = np.ceil(delta.bounds[2:]).astype(int)
    wet = water(int(x),int(y),int(r-x),int(b-y))
    sh.prepare(after)
    sh.prepare(before)
    # A deterministic sub-millimetre nudge assigns edge-centre ties to
    # exactly one neighbour. Never drop a cell on a quantized shared edge.
    yy,xx = np.where(wet==0)
    xx,yy = x+(xx+.5)/8+1e-8,y+(yy+.5)/8+1e-9
    weight = (111.195**2/(26*30*64))*np.cos(np.radians(50-yy/30))
    gain = sh.contains_xy(after,xx,yy).astype(int)-sh.contains_xy(before,xx,yy)
    cells = np.zeros(1050*1092,dtype=bool)
    for start,end in old[2]:
        cells[start:end] = True
    j,i = np.mgrid[(y+300)//2:(b+300)//2+1,(x+312)//2:(r+312)//2+1]
    xx,yy = i*2-311+1e-8,j*2-299+1e-9
    mask = sh.intersects_xy(delta,xx,yy)
    cells[(1092*j+i)[mask]] = sh.contains_xy(after,xx,yy)[mask]
    runs = np.flatnonzero(np.diff(np.r_[False,cells,False])).reshape(-1,2)
    return old[1]+round(float(np.sum(gain*weight))),runs.tolist()


def compile_edition():
    atlas, gis = read('survey'), read('gis-data')
    prior = json.loads((OUT/'interfaces.json').read_text())
    edited = deepcopy(prior)
    lines,shapes = edited['arcs'],edited['shapes']
    updated = set()
    def raw(n):
        return np.array(lines.get(str(n)) or atlas['arcs'][n-1]).reshape(-1,2)
    def write(n,line):
        if n is None:
            n = max(map(int,lines))+1
        lines[str(n)] = line.astype(int).ravel().tolist()
        updated.add(n)
        return n
    def split(n,i):
        line = raw(n)
        write(n,line[i:])
        return write(None,line[:i+1])
    def join(n,start,anchors,end):
        # Local control sections in lon,lat, passing through the drainage
        # divides. Sample the ridge between fixes at 1/2 unit resolution.
        pts = np.vstack([start,(np.array(anchors)-[72,50])*[832,-960],end])
        trace = [start]
        for a,b in zip(pts,pts[1:]):
            step = (b-a)/32
            normal = np.array([-step[1],step[0]])/np.linalg.norm(step)
            length = int(np.ceil(np.linalg.norm(step)/.5))
            for j in range(1,length):
                t = j/length
                point = ((1-t)*a+t*b)/32
                candidates = point+np.arange(-3,4)[:,None]*.25*normal
                x,y = np.rint((candidates+[312,300])*2-.5).astype(int).T
                bias = np.argmax(dem[y,x].astype(float)-np.arange(-3,4)**2*2.5)-3
                trace.append(point*32+normal*8*bias*np.sin(np.pi*t))
            trace.append(b)
        return write(n,np.rint(trace))
    dem = np.memmap('build/m507/height.bin',dtype='<i2',mode='r',shape=(4200,4368))
    # Shouchun controls the Huai bank and Dingyuan basin. Hefei keeps the
    # southeast Fei valley and Chaohu approach. The Yangtze front shifts
    # west in the late atlas. Keep every existing river segment intact.
    upper = split(390,14)
    front = [(118.51,32.64),(118.46,32.46),(118.36,32.32),(118.17,32.24),
             (118.03,32.12),(117.88,32.07),(117.73,32.04),(117.59,32.12)]
    ridge = [(117.44,32.16),(117.32,32.11),(117.22,32.11)]
    join(409,raw(390)[0],front+ridge,raw(427)[0])
    west = split(735,15)
    west_late = split(952,15)
    join(733,raw(390)[0],front+ridge,raw(735)[0])
    late = join(None,raw(935)[0],[(118.31,32.85),(118.22,32.78),(118.06,32.69),
        (117.97,32.52),(117.91,32.37),(117.80,32.26),(117.63,32.18)]+ridge,raw(952)[0])
    # Jiaolai. The northern section follows the sampled HydroRIVERS
    # 40440933 valley. Preserve the common coastal endpoint and close to
    # the existing bay edge. No Yuan canal, no new channel or navigation.
    valley = [(119.704,37.128),(119.64,37.075),(119.57,37.052),(119.60,37.01),
        (119.58,36.95),(119.59,36.86),(119.53,36.78),(119.53,36.75),
        (119.59,36.69),(119.63,36.63)]
    junction = np.rint((np.array([119.64,36.53])-[72,50])*[832,-960])
    north = join(None,raw(781)[0],valley,junction)
    south = [(119.72,36.45),(119.83,36.39),(119.92,36.32),(120.05,36.27),
             (120.15,36.24),(120.31,36.36),(120.45,36.33),(120.52,36.20),(120.48,36.14)]
    join(209,junction,south,raw(209)[-1])
    for flank in (770,992):
        old = raw(flank)
        keep = np.where(old[:,0]/832+72<119.46)[0][0]
        write(flank,np.vstack([junction,old[keep:]]))
    join(772,junction,[(119.77,36.46),(119.95,36.42),(120.13,36.41),
                  (120.31,36.47),(120.48,36.52),(120.58,36.48)],raw(772)[-1])

    def revise(idx,substitutions):
        old = prior['shapes'].get(str(idx),atlas['shapes'][idx])
        ring, = old[0]
        assert substitutions.keys()<=set(ring)
        new = [k for n in ring for k in substitutions.get(n,[n])]
        shapes[str(idx)] = [[new],*old[1:]]
        shapes[str(idx)][1:] = changes(geometry(prior,atlas,idx),geometry(edited,atlas,idx),old)
    revise(108,{390:[upper,390]})
    revise(16,{-409:[-409,-upper,363]})
    revise(107,{363:[]})
    for i in (222,316):
        revise(i,{-733:[west,-733,-upper,363]})
    revise(238,{363:[]})
    for i in (332,365):
        revise(i,{-733:[west_late,-late,935]})
    revise(354,{733:[late],935:[]})
    for i in (225,246,271,319):
        revise(i,{-735:[-735,-west]})
    for i in (335,366):
        revise(i,{-952:[-952,-west_late]})
    revise(36,{-209:[-209,-north]})
    revise(117,{209:[north,209]})
    for i in (254,297,377):
        revise(i,{-771:[-north,781,-771]})
    for i,n in [(255,772),(378,993)]:
        revise(i,{n:[north,772]})
    revise(258,{781:[]})
    revise(381,{781:[],-993:[-772]})
    strokes = river_strokes(edited)
    mask = cv2.dilate(curves.coast_mask(),cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9)))
    controls = {str(n):c for n in sorted(updated) if str(n) not in strokes
                and (c:=curves.curve(raw(n)/32,mask))}
    audit(atlas,gis,prior,edited,updated)
    delta = {table:{k:v for k,v in edited[table].items() if prior[table].get(k)!=v}
             for table in ('arcs','shapes')}
    (REPORT/'changes.json').write_text(compact(dict(**delta,curves=controls))+'\n')
    return dict(**edited,curves=controls,riverStrokes=strokes)


def audit(atlas,gis,prior,edited,updated):
    records,checked,features = [],set(),[]
    group = ['hefei','jiujiang','guangling','lujiang','donglai','beihai','chengyang']
    for date,sites in atlas['dates'].items():
        keys = [k for k in group if k in sites]
        ids = [sites[k] for k in keys]
        before,after = [[geometry(src,atlas,i) for i in ids] for src in (prior,edited)]
        gap = sh.union_all(before).symmetric_difference(sh.union_all(after)).area
        overlap = sum(p.area for p in after)-sh.union_all(after).area
        assert max(gap,abs(overlap))<1e-6,(date,gap,overlap)
        def coverage(src):
            cells = np.zeros(1050*1092,dtype='u1')
            for i in ids:
                for start,end in src['shapes'].get(str(i),atlas['shapes'][i])[2]:
                    cells[start:end] += 1
            return cells
        cells = coverage(edited)
        assert cells.max()==1 and np.array_equal(cells,coverage(prior)), date
        refs = Counter()
        for i in sites.values():
            for r in edited['shapes'].get(str(i),atlas['shapes'][i])[0]:
                refs.update(r)
        assert all(refs[n]==refs[-n]<=1 for n in updated)
        for k,i,p in zip(keys,ids,after):
            assert p.contains(sh.Point(gis['dates'][date]['sites'][k][0])),(date,k)
            if i not in checked:
                features.append(dict(type='Feature',properties=dict(id=k,shape=i),
                    geometry=dict(type='Polygon',coordinates=[[ll(q) for q in p.exterior.coords]])))
                checked.add(i)
        old,new = [[src['shapes'].get(str(i),atlas['shapes'][i])[1] for i in ids] for src in (prior,edited)]
        print(date,old[:2],new[:2],new[4:])
        assert new[0]<new[1] and abs(sum(old)-sum(new))<=2,(date,new)
        records.append(dict(date=date,sites=dict(zip(keys,ids)),prior=dict(zip(keys,old)),km2=dict(zip(keys,new)),
                            gap=gap,overlap=abs(overlap)))
    (REPORT/'areas.json').write_text(compact(records)+'\n')
    (REPORT/'districts.geojson').write_text(compact(dict(type='FeatureCollection',features=features))+'\n')


def publish(service):
    edition = compile_edition()
    Path('game/map-shores.js').write_text('// Generated by tools/shore/valleys.py from the dated GIS and surveyed approach.\n'
        'globalThis.GameShores='+compact(dict(**edition,service=service))+';\n')


if __name__=='__main__':
    publish(json.loads((OUT/'passage.json').read_text()))

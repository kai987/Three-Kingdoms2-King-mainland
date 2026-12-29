"""Derive the two new districts from the published dated arc and water surveys.

Run at repository root with source on PYTHONPATH. Nothing is written to the
physical survey or to the older, replayable atlas.
"""
import hashlib
import json
import math
from pathlib import Path
import runpy
import sys

import numpy as np
import shapely as sh

sys.path.insert(0, 'tools/shore')
from terrain import compact, read, water

OUT = Path('docs/verification/diannong')
atlas, gis, shore = map(read, ('survey', 'gis-data', 'shores'))
# Actual seat, dry anchor, and the old board registration used by route animations.
sites = {
    'xiangcheng': [[1081.4,484.5], '襄城', [757,365], {'normal':[1.5,0,1]}],
    'piling': [[1247.22,546.9], '毗陵', [1107,432], {'normal':[0,-1,1]}],
}
# The changes in ownership of these inferred county areas follow the old
# terrain survey. Keep parentage for supplies independent from the GIS cuts.
# Start and end refer to existing directed boundary vertices. Follow the
# watershed south of the Yangzi and the rolling land south of Yangdi/Xu.
cuts = {
    14: ('xiangcheng',335,15,344,-1,[(1076,479.5),(1078.75,480),(1082.25,480.5),(1085,482),
        (1087.25,485.5),(1090,486.75),(1092,490),(1091,493),(1088,495.5),(1085,496.8),(1082,495)]),
    330: ('xiangcheng',929,17,930,-1,[(1079.25,479.75),(1082.25,480.5),(1085,482),
        (1087.25,485.5),(1090,486.75),(1092,490),(1091,493),(1089.5,496)]),
    15: ('piling',-455,6,391,-1,[(1242,552.6),(1239.25,551.25),(1237,548.25),
        (1234.75,546.5),(1233,542.25),(1229.5,540),(1226.25,537.75)]),
    341: ('piling',-948,0,963,12,[(1234.5,546.75),(1237.25,549.25),(1241,551.5),
        (1246.25,552),(1249.5,550.5),(1252,548),(1256.5,547.5),(1259.25,545),(1262.5,544)]),
    449: ('piling',-1075,19,1076,12,[(1234,545.75),(1237.25,549.25),(1241,551.5),(1246.25,552)]),
}
cuts[221]=cuts[245]=cuts[15]
cuts[364]=cuts[330]
# Site-specific internal divides. The latter two are listed west to east.
extra=[]
strokes={}
BASE=100000
def line(ref):
    k=abs(ref)
    row=extra[k-BASE] if k>=BASE else shore['arcs'].get(str(k)) or atlas['arcs'][k-1]
    return (np.array(row).reshape(-1,2)/32)[::1 if ref>0 else -1]


def append(coords):
    xy=np.rint(np.array(coords)*32).astype(int).flatten().tolist()
    if xy not in extra:
        extra.append(xy)
    return BASE+extra.index(xy)


def polygon(rings):
    shapes=[]
    for ring in rings:
        arcs=[line(k) for k in ring]
        assert all(np.array_equal(a[-1],b[0]) for a,b in zip(arcs,arcs[1:]+arcs[:1]))
        shapes.append(sh.Polygon(np.vstack([p[:-1] for p in arcs])))
    result=sh.union_all(shapes)
    assert result.is_valid, sh.is_valid_reason(result)
    return result


def runs(idx):
    if not len(idx):
        return []
    stop=np.flatnonzero(np.diff(idx)>1)
    return np.column_stack([idx[np.r_[0,stop+1]],idx[np.r_[stop,len(idx)-1]]+1]).tolist()


def area(p):
    x,y,xe,ye=p.bounds
    x,y=math.floor(x),math.floor(y)
    wet=water(x,y,math.ceil(xe)-x,math.ceil(ye)-y)
    yy=y+(np.arange(wet.shape[0])+.5)/8
    xx=x+(np.arange(wet.shape[1])+.5)/8
    inside=sh.contains_xy(p,xx[None,:],yy[:,None]) & (wet==0)
    return round(float(inside.sum(axis=1)@np.cos(np.radians(50-yy/30)))*111.195**2/(26*30*64))


def district(idx):
    key,a,i,b,j,way=cuts[idx]
    rings,total,old=shore['shapes'].get(str(idx)) or atlas['shapes'][idx]
    root=rings[0]
    # Cut only the named arc. Its other district must use the same pieces
    # in reverse order, including the original channel paint intervals.
    split={}
    def ends(r,n):
        seq=line(r)
        if n==0:return [],[r]
        if n==-1:return [r],[]
        k=abs(r)
        pt=n if r>0 else len(seq)-n-1
        parts=[append(line(k)[:pt+1]),append(line(k)[pt:])]
        split[k]=parts
        for left,right,ids in shore['riverStrokes'].get(str(k),()):
            for ref,l,h in [(parts[0],0,pt),(parts[1],pt,len(seq)-1)]:
                if max(left,l)<min(right,h):
                    strokes.setdefault(ref,[]).append([max(left,l)-l,min(right,h)-l,ids])
        u,v=parts if r>0 else [-parts[1],-parts[0]]
        return [u],[v]
    left,inlet=ends(a,i)
    outlet,right=ends(b,j)
    # Orient the cut from the last vertex back to the first.
    if idx not in (341,449):
        way=way[::-1]
    seam=append([line(b)[j],*way,line(a)[i]])
    child=[inlet+root[root.index(a)+1:root.index(b)]+outlet+[seam]]
    rest=[root[:root.index(a)]+left+[-seam]+right+root[root.index(b)+1:],*rings[1:]]
    before,after,new=map(polygon,(rings,rest,child))
    assert after.intersection(new).area<1e-8 and before.symmetric_difference(after.union(new)).area<1e-8,idx
    assert new.contains(sh.Point(sites[key][0])),idx
    grid=np.concatenate([np.arange(lo,hi) for lo,hi in old])
    inside=sh.contains_xy(new,grid%1092*2-311,grid//1092*2-299)
    km=area(new)
    assert 0<km<total and inside.any() and not inside.all()
    return dict(id=key,split=split,child=[child,km,runs(grid[inside])],
                parent=[rest,total-km,runs(grid[~inside])])


if __name__=='__main__':
    variants={i:district(i) for i in cuts}
    print([(i,r['child'][1]) for i,r in variants.items()])

# No raster edits. The Xu approach crosses at the two measured banks.
roads={
    'yangdi':['yingchuan','xiangcheng',[[0,[[1078.22,475.2],[1081.2,477],[1081.75,480],[1081.4,484.5]]]],[]],
    'xu':['yingchuan','xiangcheng',[[0,[[1090.96,479.4],[1089.7,481.1],[1088.75,481.1]]],
           [1,[[1088.75,481.1],[1086.375,481.1]]],[0,[[1086.375,481.1],[1085.5,481.1],[1081.4,484.5]]]],[]],
    'wu':['wujun','piling',[[0,[[1264.12,560.7],[1261,556.8],[1257.75,554.8],[1253.86,550.84],[1247.22,546.9]]]],[]],
}


def routes():
    lib=runpy.run_path('tools/terrain-fields/derive.py')
    env=lib['samples'].__globals__
    heights=np.memmap('build/m507/height.bin','<i2','r',shape=(4200,4368))
    blocks=heights.reshape(1050,4,1092,4)
    relief=(np.maximum(0,blocks.max(axis=(1,3))).astype(float)-np.maximum(0,blocks.min(axis=(1,3)))).ravel()
    _,heat,rain=lib['lib']['temperature_rain']()
    env.update(height=heights,relief=relief,heat=heat,rain=rain,water=lib['lib']['water_access']())
    result={}
    for key,(_,_,parts,_) in roads.items():
        km=round(lib['length'](parts),1)
        samples=lib['samples'](dict(distance_km=km),parts)
        chord=math.dist(parts[0][1][0],parts[-1][1][-1])
        length=round(sum(math.dist(a,b) for _,ps in parts for a,b in zip(ps,ps[1:])),6)
        result[key]=(km,length,round(chord,6),sum(w for w,_ in parts),tuple(samples))
    return result


def verify():
    inputs=['game/map-'+f+'.js' for f in ('gis-data','survey','shores')]
    inputs+=['docs/verification/map-554/'+f for f in ('water.tif','world.gpkg')]
    inputs+=['build/m507/height.bin','tools/terrain-fields/derive.py','tools/map-567/terrain.py',
             'tools/diannong/derive.py','tools/shore/terrain.py']
    inputs+=['build/m553/climate/wc2.1_10m_'+k+'.zip' for k in ('tavg','prec')]
    report=dict(inputs={file:hashlib.sha256(Path(file).read_bytes()).hexdigest() for file in inputs},
                epochs={},segments={})
    for stamp,row in atlas['dates'].items():
        seats=gis['dates'][stamp]['sites']
        checks={}
        for city,idx in row.items():
            if idx not in variants:continue
            patch=variants[idx]
            new=patch['id']
            assert polygon(patch['parent'][0]).contains(sh.Point(seats[city][0]))
            for k in patch['split']:
                # Each divided arc must be shared and reversed.
                refs=[r for i in row.values() for ring in (shore['shapes'].get(str(i)) or atlas['shapes'][i])[0]
                      for r in ring if abs(r)==k]
                assert sorted(refs)==[-k,k],refs
            checks[new]=dict(parent_shape=idx,former_district=city,land=patch['child'][1],
                             cells=sum(b-a for a,b in patch['child'][2]))
        assert len(checks)==2
        report['epochs'][stamp]=checks
    # Check every crossed cell, including very short partial cells at bends.
    layer=water(1060,455,222,130)
    for key,(u,v,parts,_) in roads.items():
        assert parts[-1][1][-1]==sites[v][0]
        assert all(p[-1]==q[0] for (_,p),(_,q) in zip(parts,parts[1:]))
        count=[0,0]
        for wet,ps in parts:
            for a,b in zip(ps,ps[1:]):
                cuts={0.,1.}
                for p,q in zip(a,b):
                    cuts.update((n/8-p)/(q-p) for n in range(int(min(p,q)*8)+1,math.ceil(max(p,q)*8)))
                stops=sorted(cuts)
                for start,end in zip(stops,stops[1:]):
                    x,y=[p+(q-p)*(start+end)/2 for p,q in zip(a,b)]
                    assert layer[int((y-455)*8),int((x-1060)*8)]==wet,(x,y)
                    count[wet]+=1
        report['segments'][key]=count
    return report


if __name__=='__main__':
    report=verify()
    measured=routes()
    epochs={int(t):{k:q['parent_shape'] for k,q in pair.items()} for t,pair in report['epochs'].items()}
    out=Path('source/remake/diannong_data.py')
    data='"""Generated by tools/diannong/derive.py from the dated water and elevation survey."""\n'
    data+='ROADS = '+repr(measured)+'\n'
    data+='AREAS = '+repr({i:(r['child'][1],sum(b-a for a,b in r['child'][2])) for i,r in variants.items()})+'\n'
    data+='SHAPES = '+repr(epochs)+'\n'
    hosts={q['parent_shape']:q['former_district'] for pair in report['epochs'].values() for q in pair.values()}
    data+='HOSTS = '+repr(hosts)+'\n'
    view=Path('game/map-survey-view.js')
    before,tail=view.read_text().split('// BEGIN diannong survey\n')
    _,after=tail.split('// END diannong survey')
    chart=dict(sites=sites,roads=roads,variants=variants,arcs=extra,strokes=strokes)
    js=before+'// BEGIN diannong survey\n const farms='+compact(chart)+';\n // END diannong survey'+after
    report['outputs']={out.name:hashlib.sha256(data.encode()).hexdigest(),
                       'atlas':hashlib.sha256(compact(chart).encode()).hexdigest()}
    for file,content in [(out,data),(view,js),(OUT/'survey.json',json.dumps(report,indent=2)+'\n')]:
        if '--write' in sys.argv:file.write_text(content)
        else:assert file.read_text()==content,file
    print(len(epochs),'editions',report['segments'])

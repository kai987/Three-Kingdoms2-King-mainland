"""Check revised service paths, actual strokes, and local water on both sides of each gate."""
from pathlib import Path
import csv
import json
from math import dist, floor, ceil
import subprocess

import hydro
import numpy as np
from PIL import Image
import rasterio
from scipy.ndimage import label, distance_transform_edt, binary_dilation
from shapely import segmentize, get_coordinates
from shapely.geometry import LineString
from remake.travel import kilometers

out = Path('docs/verification/outlets75')
chart = json.loads(subprocess.check_output(['node','-e',"""
for(const k of ['gis-data','survey','coasts','survey-view'])require('./game/map-'+k+'.js');
const api=GameSurveyView,old=api.bohai(GameGISData),now=api.outlets(old);
const rows={};
for(const [k,[mode,points]] of Object.entries(now.paths)){
 if(points===old.paths[k][1])continue;
 const ink=rev=>api.visibleReaches(new Set(),k,mode,points,rev);
 rows[k]={old:old.paths[k][1],points,ink:ink(false),back:ink(true)};
}
process.stdout.write(JSON.stringify(rows));
"""]))
assert len(chart)==7
with rasterio.open('docs/verification/map-554/water.tif') as src:
    mask = src.read(1)
    for correction in ('map-564/guangxin','punjab/punjab','estuary/delta','river64/rivers'):
        with rasterio.open('docs/verification/'+correction+'.tif') as patch:
            i,j = src.index(*patch.xy(0,0))
            mask[i:i+patch.height,j:j+patch.width] = patch.read(1)


def cells(ps):
    for a,b in zip(ps,ps[1:]):
        cuts={0.,1.}
        for x,y in zip(a,b):
            cuts.update((n/8-x)/(y-x) for n in range(floor(min(x,y)*8)+1,ceil(max(x,y)*8)))
        ts=sorted(cuts)
        for lo,hi in zip(ts,ts[1:]):
            if dist(a,b)*(hi-lo)>1e-7:
                x,y=[v+(w-v)*(lo+hi)/2 for v,w in zip(a,b)]
                yield floor((x+312)*8),floor((y+300)*8)


def check(key,surface,wet,points):
    a,b = points.T
    i,j = a.min()-4,b.min()-4
    local=wet[j:b.max()+5,i:a.max()+5]
    x,y=a-i,b-j
    trace=np.zeros_like(local,dtype=bool)
    trace[y,x]=True
    dry=int(np.count_nonzero(~local[y,x].astype(bool)))
    # No rescue through another branch. Allow only one neighbour for diagonal steps.
    groups,n=label(binary_dilation(trace)&(local>0))
    same=len(set(groups[y,x]))==1 and groups[y[0],x[0]]>0
    rows.append([key,surface,len(a),dry,int(same)])
    assert not dry and same,(key,surface,dry)
    return distance_transform_edt(local)[y,x].min()


def km(ps):
    ll=lambda p:(72+p[0]/26,50-p[1]/30)
    return sum(kilometers(ll(a),ll(b)) for a,b in zip(ps,ps[1:]))


rows,paths,summary=[],{},[]
for rule in json.loads(Path('tools/map-556/mouths.json').read_bytes()):
    if rule.get('cut') not in chart:
        continue
    old=0
    joined=[]
    for key in rule['whole']+[rule['cut']]:
        r=chart[key]
        line=r['points']
        assert r['back']==[[m,p[::-1]] for m,p in r['ink'][::-1]]
        assert line==[pt for i,(m,ps) in enumerate(r['ink']) for pt in ps[bool(i):]]
        assert [m for m,p in r['ink']]==(['river'] if key!=rule['cut'] else
               ['sea','river'] if rule['riverEnd'] else ['river','sea'])
        old+=km(r['old'])
        if rule['riverEnd']:
            line=line[::-1]
        assert not joined or line[0]==joined[-1]
        joined+=line[bool(joined):]
        before=check(key,'former',mask,np.array(list(cells(r['old']))))
        after=check(key,'current',mask,np.array(list(cells(line))))
        assert after>=min(before,2)
    shape=LineString(joined)
    assert shape.is_simple
    ps=np.array(list(cells(joined)))
    assert np.array_equal(ps[::-1],np.array(list(cells(joined[::-1]))))
    check(rule['name'],'joined',mask,ps)
    paths[rule['name']]=get_coordinates(segmentize(shape,1/32))
    now=km(joined)
    assert now<old*.97
    summary.append([rule['name'],round(old,4),round(now,4),round(old-now,4),round(100*(1-now/old),2)])
for season in hydro.SEASONS:
    base=hydro.TILES/('' if season=='autumn' else season)
    for name,points in paths.items():
        for sheet,shift in [('world',0),('expanded',[312,300]),('detail',0)]:
            scale=16 if sheet=='detail' else 3
            grid=np.floor((points+shift)*scale).astype(int)
            a,b=grid.min(axis=0)-6
            c,d=grid.max(axis=0)+7
            if sheet!='detail':
                with Image.open(base/(sheet+'.webp')) as im:
                    wet=hydro.wet(np.asarray(im.crop((a,b,c,d))))
            else:
                wet=np.zeros((d-b,c-a),bool)
                for x in range(a//2496,(c-1)//2496+1):
                    for y in range(b//2400,(d-1)//2400+1):
                        i,j=x*2496,y*2400
                        l,t,r,u=max(a,i),max(b,j),min(c,i+2496),min(d,j+2400)
                        with Image.open(base/f'eqc-{x}-{y}.webp') as im:
                            wet[t-b:u-b,l-a:r-a]=hydro.wet(np.asarray(im.crop((l-i+1,t-j+1,r-i+1,u-j+1))))
            check(name,season+'-'+sheet,wet,grid-[a,b])
for name,header,data in [('water','section layer samples dry connected',rows),
                         ('distances','mouth old_km new_km saved_km percent',summary)]:
    with (out/(name+'.tsv')).open('w') as f:
        csv.writer(f,delimiter='\t',lineterminator='\n').writerows([header.split(),*data])
print(summary)

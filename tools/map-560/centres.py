"""Recompute area centres without using the client placement or its group IDs."""
from collections import defaultdict
import csv
import json
from pathlib import Path

import numpy as np
from scipy import ndimage

out=Path('build/m560')
def asset(name):
    return json.loads(Path('game/map-'+name+'.js').read_text().split('=',1)[1].strip(';\n'))
def read(path):
    with Path(path).open() as f:
        return {(r['epoch'],r['owner']):r for r in csv.DictReader(f,delimiter='\t')}
old=read('docs/verification/map-559/titles.tsv')
new=read(out/'signs.tsv')
assert old.keys()==new.keys()
atlas=asset('survey')
island=asset('zhouhu')
catalog=json.loads(Path('build/m550/rivers/report/map559/openings.json').read_text())['catalog']
height,width=1050,1092
dry=np.ones(height*width,bool)
for a,b in atlas['wet']:
    dry[a:b]=False
origin=np.array([-312,-300])
def grid(pair):
    return tuple(np.floor((np.array(pair)-origin)/2).astype(int)[::-1])
def points(row):
    if row['xy']!='-':
        for xy,size in zip(row['xy'].split('|'),row['sizes'].split(','),strict=True):
            yield np.array(list(map(float,xy.split(',')))),int(size)
results=[]
for date,record in catalog.items():
    sites=record['sites']
    camps=defaultdict(list)
    for key,s in sites.items():
        if s[4]!='neutral':
            camps[s[4]].append(key)
    for owner,keys in camps.items():
        if not any(int(r[date,owner]['shown']) for r in [old,new]):
            continue
        coords,weights=[],[]
        for key in keys:
            if key=='zhouhu':
                area,runs=island['area'],island['runs']
            else:
                _,area,runs=atlas['shapes'][atlas['dates'][date][key]]
            indices=np.concatenate([np.arange(a,b) for a,b in runs])
            coords.append(np.column_stack(np.divmod(indices,width)))
            valid=dry[indices]
            weights.append(valid*area/max(1,valid.sum()))
        yx=np.concatenate(coords)
        lo=yx.min(0)
        mask=np.zeros(yx.max(0)-lo+1,bool)
        mask[tuple((yx-lo).T)]=True
        parts,n=ndimage.label(mask)
        component=parts[tuple((yx-lo).T)]
        mass=np.concatenate(weights)
        def label(p):
            q=np.array(grid(p))-lo
            assert (q>=0).all() and (q<parts.shape).all() and parts[tuple(q)]>0,(date,owner,p)
            return int(parts[tuple(q)])
        def anchors(rows):
            ans={}
            for xy,size in points(rows[date,owner]):
                part=label(xy)
                assert part not in ans and dry[np.ravel_multi_index(grid(xy),(height,width))]
                ans[part]=(xy,size)
            return ans
        before,after=anchors(old),anchors(new)
        assert before.keys()<=after.keys(),(date,owner)
        for part,(xy,size) in sorted(after.items()):
            footprint=component==part
            mean=np.average(yx[footprint],axis=0,weights=mass[footprint])[::-1]*2+1+origin
            delta=np.linalg.norm(xy-mean)
            prev=before.get(part)
            was=np.linalg.norm(prev[0]-mean) if prev else None
            results.append([date,owner,new[date,owner]['label'],part,*mean,
                            *(prev[0] if prev else ['-','-']),*xy,prev[1] if prev else '-',size,was,delta])
            if date=='20810' and owner=='wei':
                assert prev and delta<=was*.5 and size>=24
with (out/'distances.tsv').open('w') as fp:
    wr=csv.writer(fp,delimiter='\t',lineterminator='\n')
    wr.writerow('epoch owner name part centre_x centre_y previous_x previous_y x y before_size size before_distance distance'.split())
    for row in results:
        wr.writerow(['-' if x is None else round(x,6) if isinstance(x,float) else x for x in row])
paired=[r for r in results if r[-2] is not None]
assert len(paired)==sum(int(x['shown']) for x in old.values())
print('paired',len(paired),'new',len(results)-len(paired),'lost',0)
for name,match in [('all',lambda r:True),('multi-seat',lambda r:int(new[r[0],r[1]]['seats'])>=2),
                   ('Cao Cao',lambda r:r[2]=='曹操')]:
    a,b=np.array([r[-2:] for r in paired if match(r)]).T
    print(name,len(a),'median before / after',round(np.median(a),3),round(np.median(b),3),
          'closer',sum(b<a-1e-6),'same',sum(abs(b-a)<=1e-6),'further',sum(b>a+1e-6),
          'at centre',sum(b<1e-6),'max increase',round(max(b-a),3))

"""Independent full-map search for adjacent coexisting roads, including roads with different endpoints."""
from pathlib import Path
import json
import shapely as sh,numpy as np
from collections import defaultdict
z=Path('build/m511')
for stage in ['before','after']:
    data=json.loads((z/stage/'map-gis-data.js').read_text().split('GameGISData=')[1].strip()[:-1])
    dates=defaultdict(set)
    for name,e in data['dates'].items():
        for i in e['roads']:dates[i].add(name)
    dry=[(i,j,sh.LineString(p)) for i,(_,_,parts,_) in enumerate(data['roads']) for j,(w,p) in enumerate(parts) if not w and sh.LineString(p).length>=6]
    tree=sh.STRtree([r[2] for r in dry])
    records={}
    for n,(i,j,p) in enumerate(dry):
        sample=sh.line_interpolate_point(p,np.arange(0,p.length,.25))
        for m in tree.query(p,predicate='dwithin',distance=1.85):
            k,l,q=dry[m]
            if n==m or i==k or not dates[i]&dates[k]:continue
            dist=sh.distance(sample,q)
            near=(dist>=.32)&(dist<=1.85)
            runs=np.where(np.diff(np.r_[False,near,False]))[0].reshape(-1,2)
            if len(runs):
                a,b=max(runs,key=lambda v:v[1]-v[0])
                if b-a>=24:
                    key=tuple(sorted((n,m)))
                    row=((b-a)*.25,i,j,k,l,round(float(np.mean(dist[a:b])),3),str(sample[(a+b)//2]),*( ':'.join(data['roads'][r][:2]) for r in [i,k]))
                    records[key]=max(records.get(key,()),row)
    print(stage,len(records),'long adjacent sections')
    (z/stage/'adjacent.tsv').write_text('length\ta\tsection\tb\tsection\tgap\tmidpoint\tfirst\tsecond\n'+''.join('\t'.join(map(str,row))+'\n' for row in sorted(records.values(),reverse=True)))

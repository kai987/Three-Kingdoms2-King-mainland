"""Check every newly drawn straight segment and every new turn in either direction."""
from pathlib import Path
import math,json
import numpy as np
z=Path('build/m511')
wet=np.memmap(z/'shore.raw','<i2','r',shape=(14400,14976))
def sections(stage):
    turns={}
    edges=set()
    roads=json.loads((z/stage/'map-gis-data.js').read_text().split('GameGISData=')[1].strip()[:-1])['roads']
    for i,(_,_,parts,_) in enumerate(roads):
        for j,(w,pts) in enumerate(parts):
            if w:continue
            p=list(map(tuple,pts))
            for a,b in zip(p,p[1:]):
                edges.add(tuple(sorted([a,b])))
            for a,b,c in zip(p,p[1:],p[2:]):
                x,y=b[0]-a[0],b[1]-a[1]
                u,v=c[0]-b[0],c[1]-b[1]
                turns[min((a,b,c),(c,b,a))]=abs(math.degrees(math.atan2(x*v-y*u,x*u+y*v))),i,j,b
    return edges,turns

def water(a,b):
    # Sample each open interval between exact grid intersections.
    cuts={0.,1.}
    for m,n in zip(a,b):
        if m!=n:
            cuts.update((u/8-m)/(n-m) for u in range(int(min(m,n)*8)+1,math.ceil(max(m,n)*8)))
    t=sorted(cuts)
    for left,right in zip(t,t[1:]):
        x,y=[int((u+(v-u)*(left+right)*.5)*8) for u,v in zip(a,b)]
        if wet[y,x]>0:return True
    return False

base,t=sections('before')
post,r=sections('after')
fresh=post-base
bad=[(a,b) for a,b in fresh if water(a,b)]
angles=sorted([r[k] for k in r.keys()-t.keys()],reverse=True)
print('new straight segments',len(fresh),'wet',len(bad),'new turns',len(angles))
print('largest changes of heading',angles[:4])
assert not bad,bad[:3]
assert max(a[0] for a in angles)<75
assert max(v for v,i,j,b in angles if b!=(983.84,463.47))<45
assert len((z/'after/adjacent.tsv').read_text().splitlines())==1

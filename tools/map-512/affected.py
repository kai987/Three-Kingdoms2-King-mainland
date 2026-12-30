"""Select tiles intersecting grade, wet and transport protection bands."""
from pathlib import Path
import numpy as np
z=Path('build/m512')
def raw(p,dtype,shape=(16800,17472)):return np.memmap(p,dtype,mode='r',shape=shape)
core=raw('build/m511/shore.raw','<i2',(14400,14976))
rim=raw('build/m510/shore.raw','<i2')
r=raw(z/'corridors.raw','u1')
c=raw(z/'clearings.raw','u1')
def cut(a,x,y):
    return a[max(0,y*1200-6):y*1200+1206,max(0,x*1248-6):x*1248+1254]
rows=['n\ttile\tgrid\tbank\troad\tapron']
for n in range(196):
    x,y=n%14,n//14
    old=min(x,y)>=2
    w=cut(core,x-2,y-2) if old else cut(rim,x,y)
    wet=int(((w>=-420)&(w<=210)).sum())
    road=int((cut(r,x,y)<51).sum())
    court=int((cut(c,x,y)<55).sum())
    use=('core' if old else 'rim') if wet or road or court else 'unchanged'
    rows.append(f'{n}\teqc-{x-2}-{y-2}\t{use}\t{wet}\t{road}\t{court}')
(z/'selection.tsv').write_text('\n'.join(rows)+'\n')

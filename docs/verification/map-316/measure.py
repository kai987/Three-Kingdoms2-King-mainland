"""Sample the actual SVG scales against native tile pixels and the sprites' alpha."""
from pathlib import Path
import json,sys
from functools import cache
from collections import Counter
import numpy as np
from PIL import Image

base=Path('build/m316')
assets=Path('game/assets')
dims={'normal':(29,19),'large':(36,27),'giant':(42,31),'outpost':(32,23)}
focus=('lean','badong','jiangxia')

@cache
def water(proj):
    n=6 if proj=='eqc' else 4
    mask=None
    for i in range(n):
        for j in range(n):
            with Image.open(assets/f'map-detail/{proj}-{i}-{j}.webp') as tile:
                rgb=np.asarray(tile,dtype=np.int16)[1:-1,1:-1]
            h,w=rgb.shape[:2]
            if mask is None:
                mask=np.zeros((n*h,n*w),bool)
            r,g,b=rgb.transpose(2,0,1)
            mask[j*h:j*h+h,i*w:i*w+w]=(b-r>31)&(g-r>15)
    return mask

@cache
def stamp(tier):
    with Image.open(assets/f'map-fort-{tier}.webp') as im:
        alpha=np.array(im.getchannel('A'))
    h,w=alpha.shape
    # SVG image defaults to xMidYMid meet. Normal faces west after mirroring.
    step=min(dims[tier][0]/w,dims[tier][1]/h)
    j,i=np.where(alpha[::3,::3]>=128)
    x=(3*i+.5-w/2)*step*(-1 if tier=='normal' else 1)
    y=(3*j+.5-h/2)*step+1
    return x,y,y>=1

@cache
def coverage(projection,tier,x,y,k):
    w=water(projection)
    a,b,wall=stamp(tier)
    ox=(x+(a*k))*8
    oy=(y+(b*k))*8
    assert ox.min()>=0 and oy.min()>=0 and ox.max()<w.shape[1] and oy.max()<w.shape[0]
    samples=w[oy.astype(int),ox.astype(int)]
    return (round(100*samples[wall].mean(),3),round(100*samples.mean(),3),int(w[int(y*8),int(x*8)]))

def measure(stage):
    result={}
    for path in sorted((base/('before' if stage=='scaled' else stage)).glob('*.json')):
        data=json.loads(path.read_bytes())
        anchors=dict(data['cities'])
        for key,m in data['markers'].items():
            p=m['p']
            k,f=m['local']
            if stage=='scaled':k*=.52/.76
            low,full,wet=coverage(data['projection'],m['tier'],*p,k)
            result[(path.stem,key)]=(low,full,wet,*p,k,f,round(float(np.linalg.norm(np.array(p)-anchors[key])),3))
    return result

if __name__=='__main__':
    stages=['before','scaled']+([] if '--baseline' in sys.argv else ['current'])
    sets=list(map(measure,stages))
    keys=sets[0].keys()
    assert len({row[0] for row in keys})==90
    for data in sets[1:]:
        assert keys==data.keys(),list(keys^data.keys())[:5]
    for name,rows in zip(stages,sets):
        vals=np.array(list(rows.values()))
        print(name,len(rows),'centres in water',int(sum(vals[:,2])),'>10%',sum(vals[:,0]>10),'max',max(vals[:,0]),'mean',round(vals[:,0].mean(),3),'whole max',max(vals[:,1]),'max shift',max(vals[:,-1]))
        for site in focus:
            print(site,rows[('mainland208-10-1',site)],'worst',max(v[0] for k,v in rows.items() if k[1]==site))
        print('severe',Counter(k[1] for k,v in rows.items() if v[0]>10).most_common(18))
    columns=['opening','id']+[name+'_'+field for name in stages for field in ['wall','full','wet','x','y','wallScale','flagScale','delta']]
    with (base/'results.tsv').open('w') as out:
        print(*columns,sep='\t',file=out)
        for k in sorted(keys):
            print(*k,*(n for data in sets for n in data[k]),sep='\t',file=out)
    if len(sets)==3:
        old,_,new=sets
        for site in focus:
            assert max(v[0] for k,v in new.items() if k[1]==site)<3
        assert sum(v[0]>10 for v in new.values())*10<=sum(v[0]>10 for v in old.values())
        assert all(new[k][5]<=.8*old[k][5] and new[k][6]/new[k][5]>old[k][6]/old[k][5] for k in keys)

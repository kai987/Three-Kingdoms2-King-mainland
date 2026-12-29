"""Offline selection and exposure. Keep slots and old v2 weights intact."""
from pathlib import Path
import sys,json,collections,hashlib
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import lil_matrix
sys.path.insert(0,'tools/turn25')
import scan,alignment


b=Path('build/art31')
d=Path('docs/verification/art31')
prior=Path('docs/verification/turn25')
officers=json.loads((prior/'officers.json').read_text())
target=collections.Counter(p[0] for p in officers.values())

new=json.loads((b/'poses.json').read_text())
boxes=json.loads((b/'boxes.json').read_text())
scan.known.update(json.loads((b/'measured.json').read_text()))
def ok(p):
    x,y=p[:2]
    return x is not None and abs(x)<=25 and -10<y<=16
def zone(p):
    x,y=p[:2]
    return 4+int(x>=10)-int(x<=-10)-3*int(y>=10)
def fresh(k):return b/'pack'/(k+'.webp')
cache=b/'descriptors.npz'
features=dict(np.load(cache)) if cache.exists() else {}
def vector(k):
    file=fresh(k)
    h=hashlib.sha256(file.read_bytes()).hexdigest()
    if h not in features:
        scan.score(file)
        features[h]=alignment.feature(file,dict(sha=h,pose=scan.known[h]))
    return features[h]
def match(keys):
    v=np.array([vector(k) for k in keys])
    sims=v@v.T-np.eye(len(v))
    return [(keys[i],keys[j],round(float(sims[i,j]),4)) for i,j in zip(*np.where(np.triu(sims,1)>=.85))]
def balance(pools):
    # Match the six reference zones while penalizing excessive repetition.
    n=len(pools)
    m=len(pools[0])
    keys=sum(pools,[])
    k=len(keys)
    quota=np.array([target[i]*10000*n/len(officers) for i in range(6)])
    eq=lil_matrix((n,2*k))
    a=lil_matrix((6,2*k))
    for j,key in enumerate(keys):
        eq[j//m,j]=1
        a[zone(new[key]),j]=1
    from scipy.sparse import vstack
    mean=10000/m
    for low,high in ((.55,1.8),(.38,2.4),(.22,3),(.12,5)):
        start,stop=int(mean*low),int(mean*high)
        steps=np.linspace(start,stop,27)
        cost=lil_matrix((k*len(steps),2*k))
        for i,step in enumerate(steps):
            ix=np.arange(k)
            cost[i*k+ix,ix]=2*(step-mean)
            cost[i*k+ix,k+ix]=-1
        bounds=np.repeat(steps**2-mean**2,k)
        lim=n*65
        result=linprog(np.r_[np.zeros(k),np.ones(k)],vstack([cost,a,-a],format='csr'),
                       np.r_[bounds,quota+lim,lim-quota],eq.tocsr(),np.full(n,10000),
                       bounds=[(start,stop)]*k+[(0,None)]*k)
        if result.success:
            w=np.rint(result.x[:k]).astype(int).reshape(n,m)
            for row in w:row[row.argmax()]+=10000-int(row.sum())
            errors=(a@np.r_[w.ravel(),np.zeros(k)]-quota)/(n*100)
            print('weights',m,w.min(),w.max(),errors.round(3))
            assert max(abs(errors))<1
            return w.tolist()
    raise ValueError('Review coverage')

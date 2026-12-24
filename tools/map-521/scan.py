"""Read-only image measurements for inspection of painted assets. No image writes."""
from pathlib import Path
from hashlib import sha256
import json, numpy as np, cv2
from collections import Counter
d=Path("docs/verification/map-521")
def rows(v,n):
    return list(map(json.loads,(d.parent/f"map-{v}"/(n+".jsonl")).read_text().splitlines()))
art=rows(520,"baseline")
h=[rows(517,"before")]+[rows(v,"selection") for v in range(517,521)]
current=rows(520,"after")
def aligned(poses):
    # The mirrored pass already undid x reflection, but anatomical L/R
    # indices must swap back before the two passes can be averaged.
    a,b=poses
    if b:
        b=b.copy()
        b[11:15]=b[13:15]+b[11:13]
        b[17:21]=b[19:21]+b[17:19]
    p=np.mean([v for v in (a,b) if v],axis=0)
    assert p[11]<p[13] and p[17]<p[19]
    return p
def eye_detail(im,poses):
    p=aligned(poses)
    side=len(im)
    width=np.linalg.norm(p[11:13]-p[13:15])*side
    pts=np.array([p[11:13],p[13:15],p[7:9],p[17:19],p[19:21]])*side
    x,y=np.maximum(0,pts.min(0)-width*.16).astype(int)
    t,b=np.minimum(side,pts.max(0)+width*.16).astype(int)
    grey=cv2.resize(im[y:b,x:t],(96,96),interpolation=cv2.INTER_AREA).astype("float32")
    return round(float(width),1),round(float(np.std(cv2.Laplacian(grey,cv2.CV_32F))/(np.std(grey)+1)),5)
data=[]
for n,r in enumerate(art):
    assert r['num']==n and r['path'].startswith('/assets/') and '..' not in r['path']
    identity=r['id']+('@royal' if n>=1220 else '')
    changed=[]
    hashes=[]
    for i,z in enumerate(h):
        v=516+i
        old=z[n]
        if i:assert old['id']==identity
        path=Path(('game' if v==520 else f'build/m{v+1}/old/game')+r['path'])
        digest=sha256(path.read_bytes()).hexdigest()
        assert digest==old['sha'],(n,v,path)
        if hashes and digest!=hashes[-1]:changed.append(v)
        hashes.append(digest)
    assert current[n]['sha']==digest
    im=cv2.imread(str(path),cv2.IMREAD_GRAYSCALE)
    assert im.shape==(current[n]['side'],)*2
    span,detail=eye_detail(im,current[n]['pose'])
    data.append(dict(n=n,id=identity,name=r['name']+('·帝服' if n>=1220 else ''),path=r['path'],
        women=r['review'] in ('women','additional'),locked=n in (20,31),years=r['years'],
        stages=changed,sha=hashes,flips=[False]+[s[n]['flip'] for s in h[1:]],
        side=len(im),eyeSpan=span,detail=detail,key=h[-1][n]['key']))
assert len(data)==len(set(r['id'] for r in data))==1224
assert sum(r['women'] for r in data)==55
assert sum(520 in r['stages'] for r in data)==327
low=np.percentile([r['detail'] for r in data],5)
for r in data:r['inspect']=bool(r['detail']<=low or r['eyeSpan']<40)
print('cutoff',low,'inspect',sum(r['inspect'] for r in data), 'changes',Counter(tuple(r['stages']) for r in data))
(d/'index.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in data))

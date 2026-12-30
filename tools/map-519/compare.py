"""Compare illustrated faces only. No gender or age inference. No image output."""
import json
import hashlib
from pathlib import Path
import os
revision = 520 if os.getenv("TK2_PORTRAITS") == "520" else 519
import sys
import numpy as np
import cv2
b=Path(f'build/m{revision}')
d=Path(f'docs/verification/map-{revision}')
base=d.parent/f'map-{revision-1}'
def records(path):
    return list(map(json.loads,path.read_text().splitlines()))
src=records(base/'baseline.jsonl')
model=b/'sface.onnx'
assert hashlib.sha256(model.read_bytes()).hexdigest()=='0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79'
cv2.setNumThreads(1)
net=cv2.FaceRecognizerSF.create(str(model),'')
def descriptor(path,row):
    assert hashlib.sha256(path.read_bytes()).hexdigest()==row['sha']
    if not any(row['pose']):return np.zeros(128,dtype='float32')
    img=cv2.imread(str(path))
    coords=np.mean([v for v in row['pose'] if v],axis=0)
    # Approximate eye centres from the measured outer corners.
    left,right,nose,m1,m2=[coords[i:i+2]*len(img) for i in (11,13,7,17,19)]
    span=right-left
    points=np.array([left+.16*span,right-.16*span,nose,m1,m2])
    features=[]
    for reflected in (False,True):
        view=img
        if reflected:
            view=img[:,::-1].copy()
            points=points[[1,0,2,4,3]].copy()
            points[:,0]=len(img)-1-points[:,0]
        info=np.r_[0,0,len(img),len(img),points.ravel(),1].astype('float32')
        v=net.feature(net.alignCrop(view,info)).ravel().copy()
        features.append(v/np.linalg.norm(v))
    v=np.mean(features,axis=0)
    return v/np.linalg.norm(v)
def scores(v):
    a=v@v.T
    return np.triu(a,1)
def report(v):
    a=scores(v[:1220])
    print('quantiles',np.percentile(a[np.triu_indices(1220,1)],[90,99,99.9,99.99,100]))
    for i,j in zip(*np.unravel_index(np.argsort(-a.ravel())[:100],a.shape)):
        print(i,src[i]['name'],j,src[j]['name'],round(float(a[i,j]),5))
if __name__=='__main__':
    mode=sys.argv[1]
    if mode in ['before','after']:
        seq=records(b/(mode+'.jsonl'))
        folder=b/'old/game' if mode=='before' else Path('game')
        if mode=='before':
            v=np.stack([descriptor(folder/src[j]['path'][1:],r) for j,r in enumerate(seq)])
        else:
            v=np.load(b/'before.npy')
            for j,(r,old) in enumerate(zip(seq,records(b/'before.jsonl'),strict=True)):
                path=folder/src[j]['path'][1:]
                assert hashlib.sha256(path.read_bytes()).hexdigest()==r['sha']
                if r['sha']!=old['sha']:
                    v[j]=descriptor(path,r)
        np.save(b/(mode+'.npy'),v)
        report(v)
    elif mode=='tiles':
        for file in sorted((b/'measured').glob('*.jsonl')):
            out=b/(file.stem+'.npy')
            if out.exists() and out.stat().st_mtime>file.stat().st_mtime: continue
            print('scoring',file.stem,flush=True)
            v=np.stack([descriptor(b/'tiles'/f"{file.stem}-{r['num']}.webp",r) for r in records(file)])
            np.save(b/(file.stem+'.npy'),v)
    else:
        raise SystemExit('before / tiles / after')

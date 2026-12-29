"""Detect atlas cuts. Decode/crop/encode square sheets with libwebp and rescore files."""
import json, subprocess, sys
import numpy as np
import cv2
from scan import b,d,score,known,model,cache

def cuts(image,n):
    edge = np.abs(np.diff(image.astype(np.float32),axis=1)).mean(axis=(0,2))
    span = image.shape[1]/n
    result = [0]
    for i in range(1,n):
        a,z = round(span*(i-.10)),round(span*(i+.10))
        result.append(int(edge[a:z].argmax())+a+1)
    return result+[image.shape[1]]

before=json.loads((d/'before.json').read_text())
def pack(key,plan):
    path=b/'raw'/(key+'.png')
    if key.startswith('t'):
        path=b/'ceremony'/(key+'.png')
    img=cv2.imread(str(path))
    n=plan['n']
    assert abs(img.shape[0]-img.shape[1])<5, (key,img.shape)
    X=plan.get('x',cuts(img,n))
    Y=plan.get('y',cuts(img.transpose((1,0,2)),n))
    print(key,X,Y,flush=True)
    rows={}
    bad=[]
    for i,file in enumerate(plan['ids']):
        y,x=divmod(i,n)
        out=b/'tiles'/f'{key}-{i:02}.webp'
        kind,ox,oy,sha,side,mirror=before[file]
        w,h=X[x+1]-X[x],Y[y+1]-Y[y]
        size=min(w,h)- (0 if n==1 else 10)
        left,top=(X[x+1]+X[x]-size)//4*2,(Y[y+1]+Y[y]-size)//4*2
        subprocess.run(['cwebp','-quiet','-crop',str(left),str(top),str(size),str(size),'-resize',str(side),str(side),'-q','95','-m','6','-exact',str(path),'-o',str(out)],check=True)
        u,v,digest=score(out,mirror)
        rows[file]=[out.stem,u,v,digest,[left,top,size]]
        if u is None or abs(u)>25 or not -10<v<=16:
            bad.append((i,u,v))
    (b/(key+'.json')).write_text(json.dumps(rows,indent=1)+'\n')
    print(key, 'rejected',len(bad),bad,'angles',[(round(r[1] or 0),round(r[2] or 0)) for r in rows.values()][:8],flush=True)
try:
    cv2.setNumThreads(1)
    for source in sys.argv[1:] or ['sheets']:
        for key,plan in json.loads((d/(source+'.json')).read_text()).items():
            if (b/(key+'.json')).exists() or not (b/'raw'/(key+'.png')).exists():continue
            if (b/'raw'/(key+'.png')).read_bytes()[-8:-4]!=b'IEND':continue
            pack(key,plan)
            cache.write_text(json.dumps(known))
finally:
    model.detector.close()

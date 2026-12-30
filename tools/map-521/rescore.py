"""Keep the 5.20 model, five-point alignment, mirrored feature mean and 0.85 cut.
Only change the correspondence of L/R landmarks before averaging."""
from scan import aligned,rows,art,d,current,data
import cv2, numpy as np,json
from pathlib import Path
from hashlib import sha256
cv2.setNumThreads(1)
model=Path('build/m520/sface.onnx')
assert sha256(model.read_bytes()).hexdigest()=='0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79'
net=cv2.FaceRecognizerSF.create(str(model),'')
def feature(path,row):
    assert sha256(Path(path).read_bytes()).hexdigest()==row['sha']
    img=cv2.imread(str(path))
    p=aligned(row['pose'])
    left,right,nose,m1,m2=[p[j:j+2]*len(img) for j in (11,13,7,17,19)]
    span=right-left
    points=np.array([left+.16*span,right-.16*span,nose,m1,m2])
    feats=[]
    for view in (img,img[:,::-1].copy()):
        assert points[0,0]<points[1,0] and points[3,0]<points[4,0]
        info=np.r_[0,0,len(img),len(img),points.ravel(),1].astype('float32')
        vec=net.feature(net.alignCrop(view,info)).ravel().copy()
        feats.append(vec/np.linalg.norm(vec))
        points=points[[1,0,2,4,3]].copy()
        points[:,0]=len(img)-1-points[:,0]
    vec=np.mean(feats,axis=0)
    return vec/np.linalg.norm(vec)
def validate():
    a=np.arange(23).tolist()
    b=a.copy()
    b[11:15]=a[13:15]+a[11:13]
    b[17:21]=a[19:21]+a[17:19]
    for test in ([a,b],[None,b],[a,None]):assert np.array_equal(aligned(test),a)
    assert len({p['sha'] for p in current})==1224
    raw=[np.mean(p['pose'],axis=0) for p in current if all(p['pose'])]
    assert len(raw)==1221 and all(abs(p[13]-p[11])<.06 for p in raw)
    assert all(r['eyeSpan']>18 for r in data)
validate()
memo={}
ids=np.array([a['id'] for a in art])
mask=np.triu(ids[:,None]!=ids[None,:],1)
women=np.array([r['women'] for r in data])
female=mask&women[:,None]&women[None,:]
assert mask.sum()==748472 and female.sum()==1485
scores={}
for version,src,folder in [(520,current,'game'),(519,rows(519,'after'),'build/m520/old/game')]:
    vectors=[]
    for j,r in enumerate(src):
        k=r['sha'],json.dumps(r['pose'])
        if k not in memo:memo[k]=feature(folder+art[j]['path'],r)
        vectors.append(memo[k])
        if j%250==0:print(version,j,flush=True)
    v=np.stack(vectors)
    assert v.shape==(1224,128) and np.isfinite(v).all()
    np.save(d/f"v{version}.npy",v)
    sim=v@v.T
    pairs=[[int(i),int(j),round(float(sim[i,j]),7)] for i,j in np.argwhere(mask&(sim>=.85))]
    pairs.sort(key=lambda p:-p[2])
    scores[version]=dict(over=len(pairs),women=int((sim[female]>=.85).sum()),max=float(sim[mask].max()),maxWomen=float(sim[female].max()),pairs=pairs)
    print(version,len(pairs),scores[version]['women'],scores[version]['maxWomen'],pairs[:3],flush=True)
(d/'scores.json').write_text(json.dumps(scores,indent=1)+'\n')

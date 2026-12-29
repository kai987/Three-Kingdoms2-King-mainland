"""Use the 5.21 anatomical landmark alignment and per-costume thumbnail framing."""
from pathlib import Path
from hashlib import sha256
import cv2, numpy as np, math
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
def frame(p):
    mx,my=p[3:5]
    height=p[10]-p[6]
    cx,cy=round(mx*200)*5,round(my*200)*5
    # Leave room for the brow, mouth, and chin, and avoid magnifying
    # already tight portraits. Exhaust source space before cutting the face.
    needed=max([abs(p[i]-mx)/.37 for i in (11,13,15,17,19)]+
               [abs(p[i]-my)/.46 for i in (12,14,16,18,20)]+[.48,2.72*height])
    span=min(940,math.ceil(needed*100)*10,2*min(cx,1000-cx,cy,1000-cy)-10)
    assert span>0
    return [cx,cy,span]
def measure(p,f):
    x,y,s=f[:3]
    def delta(i):
        return [(1000*p[i]-x)/(.8*s),(1000*p[i+1]-y)/s]
    offset=max(map(abs,delta(3)))
    margin=.5-max(abs(v) for i in (11,13,15,17,19) for v in delta(i))
    return offset,margin

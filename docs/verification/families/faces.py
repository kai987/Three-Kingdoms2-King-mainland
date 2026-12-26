"""Read-only 5.21 five-point measurement of the delivered game portraits."""
from pathlib import Path
import hashlib
from hashlib import sha256
import cv2
import sys
import numpy as np

work=Path('build/m524')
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
model=Path('build/m524/sface.onnx')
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
assert hashlib.sha256((work/'model.task').read_bytes()).hexdigest()=='64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff'
# Keep the 5.17 landmark order for compatibility with the 5.21 mirror fix.
import math
sys.modules["tensorflow"]=None
import mediapipe as mp
from mediapipe.tasks.python import vision
opts=vision.FaceLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_path=str(work/'model.task')),num_faces=1,min_face_detection_confidence=.35,min_face_presence_confidence=.32,output_facial_transformation_matrixes=True)
detector=vision.FaceLandmarker.create_from_options(opts)
def detect(img,k):
 result=detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.ascontiguousarray(img)))
 if not result.face_landmarks:return None
 m=np.array(result.facial_transformation_matrixes[0])[:3,:3]
 v=m[:,2]/np.linalg.norm(m[:,2])
 x=k*math.degrees(math.atan2(v[0],v[2]))
 y=math.degrees(math.asin(v[1]))
 roll=math.degrees(math.atan2(m[1,0],m[0,0]))*k
 a=np.array([(p.x,p.y) for p in result.face_landmarks[0]])
 if k<0:a[:,0]=1-a[:,0]
 eye=a[[33,263,133,362]].mean(axis=0)
 mid=(a[234]+a[454])*.5
 return [round(float(c),5) for c in [x,y,roll,*mid,*eye,*a[1],*a[152],*a[[33,263,13,61,291,10]].ravel()]]
paths = sorted(Path('game/assets/frontier').glob('kin-*.webp'))
assert len(paths)==96
vectors = []
samples = []
for path in paths:
    img=cv2.imread(str(path))
    assert img.shape == (224,224,3)
    pose=[detect(img,1),detect(img[:,::-1],-1)]
    if not any(pose):
        print('manual',path.name)
        continue
    vectors.append(feature(str(path),dict(pose=pose,sha=hashlib.sha256(path.read_bytes()).hexdigest())))
    samples.append(path.name)
sim=np.stack(vectors)@np.stack(vectors).T
x,y=np.unravel_index(np.triu(sim,1).argmax(),sim.shape)
print('scored',len(samples),'max',round(float(sim[x,y]),4),samples[x],samples[y])
for i,j in zip(*np.where(np.triu(sim,1)>=.85)):
    print(samples[i],samples[j],float(sim[i,j]))
detector.close()
assert len(samples)==96 and sim[x,y]<.85

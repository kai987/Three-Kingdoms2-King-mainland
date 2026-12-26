"""Read-only 5.21 five-point measurement of the delivered game portraits."""
from pathlib import Path
import hashlib
import json
import sys
import numpy as np

work=Path('build/m524')
sys.path.insert(0,str(work))
from landmarks import aligned, feature, measure, frame
assert hashlib.sha256((work/'model.task').read_bytes()).hexdigest()=='64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff'
# Keep the 5.17 landmark order for compatibility with the 5.21 mirror fix.
import math
import cv2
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
out=Path('docs/verification/map-564')
changed=json.loads((out/'portraits.json').read_text())
base=[json.loads(s) for s in (out.parent/'map-522/selection.jsonl').read_text().splitlines()]
reference={r['id']:v for r,v in zip(base,np.load(out.parent/'map-522/after.npy'),strict=True)}
reports={}
active={}
prior=json.loads((out.parent/'map-524/results.json').read_text())
for record in changed+prior:
    path=record['path']
    if path in active:continue
    raw=Path('game'+path)
    assert hashlib.sha256(raw.read_bytes()).hexdigest()==record['sha']
    img=cv2.imread(str(raw))[:,:,::-1]
    pose=[detect(img,1),detect(img[:,::-1],-1)]
    x,y,w,mirror=record['frame']
    if not any(pose):
        u,v,w=(x-w/2)/1000,(y-w/2)/1000,w/1000
        s=len(img)
        detail=img[round(v*s):round((v+w)*s),round(u*s):round((u+w)*s)]
        pose=[detect(detail,1),detect(detail[:,::-1],-1)]
        for p in pose:
            if p:
                for i in range(3,len(p)):p[i]=p[i]*w+(u if i%2 else v)
    assert any(pose),path
    identity=record['id']+('@later' if '/later/' in path else '')
    active[path]=identity
    reference[identity]=feature(raw,dict(sha=record['sha'],pose=pose))
    if record in changed:
        p=aligned(pose).tolist()
        offset,margin=measure(p,record['frame'])
        reports[identity]=dict(offset=round(offset,5),margin=round(margin,5),pitch=round(p[1],4),
                               frame=frame(p)+[mirror],observed=record['frame'])
detector.close()
for identity,report in reports.items():
    matches=sorted([(float(reference[identity]@v),k) for k,v in reference.items() if k.split('@')[0]!=identity.split('@')[0]],reverse=True)
    if identity=='san14-candidate-0501':
        report['cao_pi']=float(reference[identity]@reference['san14-candidate-0526'])
    report.update(maximum=matches[0],review=[r for r in matches if r[0]>=.85])
    print(identity[-12:],report['offset'],report['margin'],report['frame'],report['maximum'],flush=True)
(out/'faces.json').write_text(json.dumps(reports,indent=1)+'\n')

assert len(reference)==1265 and len(reports)==13
for r in reports.values():
    assert r['offset']<=.05 and r['margin']>0 and r['pitch']>-10
    assert not r['review']

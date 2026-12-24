"""Measure original, candidate, or installed WebPs using CPU face landmarks."""
import hashlib,json,math,sys
from pathlib import Path
import numpy as np
import cv2
sys.modules["tensorflow"]=None  # Do not import optional training libraries during inference.
import mediapipe as mp
from mediapipe.tasks.python import vision
import os
revision=int(os.environ['TK2_PORTRAITS']) if os.getenv('TK2_PORTRAITS') in {'518','519','520'} else 517
b=Path(f'build/m{revision}')
opts=vision.FaceLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_path=str(b/'model.task')),num_faces=1,min_face_detection_confidence=.35,min_face_presence_confidence=.32,output_facial_transformation_matrixes=True)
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
d=Path(f'docs/verification/map-{revision}')
base=[json.loads(s) for s in (d/'baseline.jsonl').read_text().splitlines()]
def measure(path,row):
 img=cv2.imread(str(path))[:,:,::-1]
 pair=[detect(img,1),detect(img[:,::-1],-1)]
 if not any(pair):
  u,v,w=base[row['num']]['crop']; s=len(img)
  face=img[round(v*s):round((v+w)*s),round(u*s):round((u+w)*s)]
  pair=[detect(face,1),detect(face[:,::-1],-1)]
  for p in pair:
   if p:
    for j in range(3,len(p)):p[j]=p[j]*w+(u if j%2 else v)
 return dict(num=row['num'],side=len(img),pose=pair,sha=hashlib.sha256(Path(path).read_bytes()).hexdigest())
def run(out,rows,prefix=''):
 counts=np.zeros(10,int)
 with out.with_suffix('.tmp').open('w') as f:
  for r in rows:
   a=measure(prefix+r['path'],r)
   print(json.dumps(a),file=f)
   k=9
   if any(a['pose']):
    x,y=map(float,np.mean([v[:2] for v in a['pose'] if v],axis=0))
    k=4+(x>=10)-(x<=-10)+3*((y<=-10)-(y>=10))
   counts[k]+=1
 out.with_suffix('.tmp').replace(out)
 print(out,counts,flush=True)
(b/'measured').mkdir(exist_ok=True)
try:
 if sys.argv[1:]==['before']:
  run(b/'before.jsonl',base,str(b/'old/game'))
 elif sys.argv[1:]==['after']:
  run(b/'after.jsonl',base,'game')
 elif len(sys.argv)==1:
  for key in json.loads((d/'sheets.json').read_text()):
   path=b/'meta'/(key+'.json')
   dest=b/'measured'/(key+'.jsonl')
   if revision>=519 and (not path.exists() or dest.exists() and dest.stat().st_mtime>path.stat().st_mtime):continue
   meta=json.loads(path.read_text())
   run(b/'measured'/(key+'.jsonl'),meta['tiles'])
 else:raise SystemExit('usage: measure.py [before|after]')
finally:
 detector.close()

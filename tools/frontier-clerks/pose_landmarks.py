"""Measure original, candidate, or installed WebPs using CPU face landmarks."""
import hashlib,math,sys
from pathlib import Path
import numpy as np
sys.modules["tensorflow"]=None  # Do not import optional training libraries during inference.
import mediapipe as mp
from mediapipe.tasks.python import vision
b=Path('build/m520')
assert hashlib.sha256((b/'model.task').read_bytes()).hexdigest() == '64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff'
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

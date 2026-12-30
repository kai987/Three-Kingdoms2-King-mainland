"""Use aperture and smile blendshapes as visual review cues, not emotion labels."""
import json,sys
from pathlib import Path
import os
revision = 520 if os.getenv("TK2_PORTRAITS") == "520" else 519
import cv2,numpy as np
sys.modules['tensorflow']=None
import mediapipe as mp
from mediapipe.tasks.python import vision
d=Path(f'docs/verification/map-{revision}')
b=Path(f'build/m{revision}')
cv2.setNumThreads(1)
opts=vision.FaceLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_path=str(b/'model.task')),num_faces=1,min_face_detection_confidence=.35,min_face_presence_confidence=.32,output_face_blendshapes=True)
base=list(map(json.loads,(d/'baseline.jsonl').read_text().splitlines()))
def metric(file):
    image=cv2.imread(str(file))
    for view in [image,image[:,::-1]]:
        pred=model.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.ascontiguousarray(view[:,:,::-1])))
        if pred.face_blendshapes:
            v={p.category_name:p.score for p in pred.face_blendshapes[0]}
            return [round(v['jawOpen'],4),round((v['mouthSmileLeft']+v['mouthSmileRight'])/2,4),round((v['browDownLeft']+v['browDownRight'])/2,4)]
with vision.FaceLandmarker.create_from_options(opts) as model:
    if sys.argv[1]=='before':
        with (b/'expressions.jsonl').open('w') as out:
            for r in base:
                print(json.dumps([r['num'],metric(b/'old/game'/r['path'][1:])]),file=out,flush=True)
    else:
        for f in sorted((b/'meta').glob('*.json')):
            dest=b/(f.stem+'.expressions.json')
            if not dest.exists():
                data={t['num']:metric(t['path']) for t in json.loads(f.read_text())['tiles']}
                dest.write_text(json.dumps(data)+'\n')

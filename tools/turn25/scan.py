"""Measure each displayable portrait independently, keeping the original files immutable."""
import sys, json, subprocess, hashlib
from pathlib import Path
import cv2
import numpy as np
sys.path.insert(0,'tools/frontier-clerks')
from measure import groups
import pose_landmarks as model

b=Path('build/turn25')
d=Path('docs/verification/turn25')
assets=Path('game/assets')
cache=b/'angles.json'
known=json.loads(cache.read_text()) if cache.exists() else {}
def score(path, mirror=False):
    h=hashlib.sha256(path.read_bytes()).hexdigest()
    if h not in known:
        img=cv2.imread(str(path))[:,:,::-1]
        view=[model.detect(img,1),model.detect(img[:,::-1],-1)]
        if not any(view):
            side=len(img)
            img=img[side//10:side*9//10,side//10:side*9//10]
            view=[model.detect(img,1),model.detect(img[:,::-1],-1)]
            for v in view:
                if v:v[3:]=[c*.8+.1 for c in v[3:]]
        known[h]=view
    poses=[v for v in known[h] if v]
    if not poses:return [None,None,h]
    x,y=map(float,np.mean([v[:2] for v in poses],axis=0))
    return [round(-x if mirror else x,6),round(y,6),h]
def paths():
    for name,(p,m) in groups().items():yield 'officer',p,m
    frames,later=json.loads(subprocess.check_output(['node','-e',"require('./game/officer-paintings.js');console.log(JSON.stringify([PortraitFraming,PortraitLater]))"]))
    for folder in ['officers/later','court/rulers/later','court/rulers/imperial','court/rulers/imperial/later','court/people']:
        for p in sorted((assets/folder).glob('*.webp')):
            name=p.stem+('@royal' if '/imperial' in folder else '')
            table=later if folder.endswith('/later') else frames
            yield folder,p,bool(table.get(name,[0])[-1])
    for p in sorted((assets/'frontier').glob('*.webp')):
        if p.stem in ('world-zhouhu-chief','world-zhouhu-guard'):continue
        yield p.stem.split('-')[0],p,False
def scan():
    from collections import Counter
    rows={}
    for kind,p,mirror in paths():
        x,y,h=score(p,mirror)
        rows[str(p)]=[kind,x,y,h,cv2.imread(str(p)).shape[0],mirror]
    print(len(rows),Counter(r[0] for r in rows.values()))
    print('over 25',Counter(r[0] for r in rows.values() if r[1]!=None and abs(r[1])>25))
    print('undetected',[p for p,r in rows.items() if r[1]==None])
    return rows
if __name__=='__main__':
    cv2.setNumThreads(1)
    try:
        rows=scan()
        (d/(sys.argv[1]+'.json')).write_text(json.dumps(rows).replace('], ','],\n')+'\n')
    finally:
        cache.write_text(json.dumps(known))
        model.detector.close()

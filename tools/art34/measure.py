"""Compare the same person before and after the direct crop, without moving any pixels."""
import json
from pathlib import Path
import sys
from hashlib import sha256

import cv2
import numpy as np
sys.path.insert(0, 'tools/turn25')
import alignment
import scan

work = Path('build/art34')
rows = json.loads((work/'rows.json').read_text())
pages = {}
for source in sorted(work.glob('pages*.json')):
    pages.update(json.loads(source.read_text()))
cache = work/'stats'
cache.mkdir(exist_ok=True)
descriptors = work/'features'
descriptors.mkdir(exist_ok=True)


def get(path):
    h = sha256(path.read_bytes()).hexdigest()
    stat, vec = cache/(h+'.json'), descriptors/(h+'.npy')
    if not stat.exists() or not vec.exists():
        x,y,s = scan.score(path)
        assert h == s
        if x is None:
            return None
        v = scan.known[h]
        feature = alignment.feature(path,dict(sha=h,pose=v))
        np.save(vec,feature)
        stat.write_text(json.dumps(v))
    return alignment.aligned(json.loads(stat.read_text())),np.load(vec),h


def zone(x,y,*_):
    return 4 + int(x>=10) - int(x<=-10) - 3*int(y>=10)


def check(key,person):
    before,after = work/'before'/(person+'.webp'),work/'candidates'/(key+'.webp')
    old,prior,h = get(before)
    assert h == rows[person]['h']
    assert abs(old[0]-rows[person]['x']) < 0.00001 and abs(old[1]-rows[person]['y']) < 0.00001
    new = get(after)
    issues=[]
    out = dict(person=person,issues=issues,sha=sha256(after.read_bytes()).hexdigest())
    if new is None:
        issues.append('missing')
        return out
    v,vec,sha = new
    a,b,roll = v[:3]
    dx,dy,dr = v[:3]-old[:3]
    match = float(vec@prior)
    shift = max(abs((v-old)[[5,6,9,10]]))
    if abs(a)>25 or not -10<b<=16 or (abs(a)<10 and (b>=5 if person.startswith('local-') else b>0)):
        issues.append('limit')
    if zone(*v) != zone(*old):
        issues.append('zone')
    if max(abs(dx),abs(dy),abs(dr))>2:
        issues.append('angle')
    if shift>.02 or not .48<=v[10]<=.80:
        issues.append('frame')
    if match<.72:
        issues.append('identity')
    # A printed gutter cannot be part of any of the 274 x 274 in-game tiles.
    img=cv2.imread(str(after))
    assert img.shape == (274,274,3)
    if max(np.sum(np.max(abs(edge.astype(float)-[92,96,73]),axis=1)<14)
           for edge in (img[0],img[-1],img[:,0],img[:,-1]))>80:
        issues.append('gutter')
    def head(path):
        pixels=cv2.imread(str(path),0)
        # As in art33, use the highlight on the bun or hat on the dark background.
        mask=pixels[:,42:-42]<165 if person.startswith('local-') else pixels[:,85:-108]>62
        return int(np.argmax(mask.sum(axis=1)>=4))
    gap=(head(before),head(after))
    out['gap']=gap
    if not 0<gap[1]<=27 or abs(gap[0]-gap[1])>5:
        issues.append('gap')
    out.update(x=round(float(a),6),y=round(float(b),6),zone=zone(*v),match=round(match,5),
               delta=[round(float(z),6) for z in (dx,dy,dr)],shift=round(float(shift),6))
    return out


def run():
    dest=work/'trials'
    dest.mkdir(exist_ok=True)
    for p in sys.argv[1:] or sorted(x.stem for x in (work/'raw').glob('*.png')):
        if p=="p001":
            for person,row in rows.items():
                if row["n"]>=274:
                    assert get(work/"before"/(person+".webp"))[2]==row["h"]
        trials={}
        for i,who in enumerate(pages[p],1):
            key=f'{p}-{i:02}'
            trials[key]=check(key,who)
        (dest/(p+'.json')).write_text(json.dumps(trials,indent=1)+'\n')
        print(p,sum(not v['issues'] for v in trials.values()),[(k,v['issues']) for k,v in trials.items() if v['issues']],flush=True)


if __name__=='__main__':
    try:
        run()
    finally:
        scan.model.detector.close()

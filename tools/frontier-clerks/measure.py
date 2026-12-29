"""Offline, read-only pose and similarity metrics for existing game drawings."""
import collections, hashlib, json, subprocess, sys
from pathlib import Path
import numpy as np
import cv2

build = Path('build/clerks')
out = Path('docs/verification/frontier-clerks')
root = Path('game/assets/frontier')

def groups():
    roster = json.loads(subprocess.check_output(['node','-e',"""
    require('./game/officer-paintings.js'); require('./game/court-rulers.js');
    const p = require('./game/portraits.js').create();
    const ids = new Set([...Object.keys(OfficerPaintings), ...Object.keys(CourtRulers), 'world-zhouhu-chief','world-zhouhu-guard']);
    console.log(JSON.stringify([...ids].map(id => [id,p.asset(id,'detail')])));
    """]))
    return {k: (Path('game' + a['path']),bool(a.get('mirror'))) for k,a in roster}

if __name__=='__main__':
    # Share the two-view estimator used for officers. The old command-line
    # driver processes its own frozen atlas and is intentionally not run here.
    import pose_landmarks as model
    cv2.setNumThreads(1)
    cache = build / 'angles.json'
    known = json.loads(cache.read_text()) if cache.exists() else {}
    def score(path, mirror=False):
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        if sha not in known:
            img = cv2.imread(str(path))[:,:,::-1]
            view = [model.detect(img,1),model.detect(img[:,::-1],-1)]
            if not any(view):
                side = len(img)
                img = img[side//10:side*9//10,side//10:side*9//10]
                view = [model.detect(img,1),model.detect(img[:,::-1],-1)]
                for p in view:
                    if p:
                        p[3:] = [v*.8+.1 for v in p[3:]]
            known[sha] = view
        views = [v for v in known[sha] if v]
        if views:
            x,y = map(float,np.mean([v[:2] for v in views],axis=0))
            if mirror: x = -x
            zone = 4+(x>=10)-(x<=-10)+3*((y<=-10)-(y>=10))
            return [zone,round(x,3),round(y,3),sha]
        return [-1,None,None,sha]
    try:
        for key in sys.argv[1:]:
            paths = groups() if key == 'officers' else {
                p.stem:(p,False) for p in sorted((root if key=='local' else build/'tiles').glob('local-*.webp' if key=='local' else '*.webp'))}
            if key == 'local':
                # Rechecking an installed version must see the same 290 original portraits.
                baseline = json.loads((out/'local.json').read_text())
                paths = {k: paths[k] for k in baseline}
            data = {k:score(*v) for k,v in paths.items()}
            if key == 'local':
                assert len(data) == 290 and all(row[3]==baseline[k][3] for k,row in data.items())
            dest = (out if key == 'officers' else build) / (key+'.json')
            dest.write_text(json.dumps(data,indent=None,separators=(', ',': ')).replace('], ','],\n')+'\n')
            print(key,len(data),collections.Counter(v[0] for v in data.values()),flush=True)
            cache.write_text(json.dumps(known))
    finally:
        model.detector.close()

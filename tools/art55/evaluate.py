"""Measure candidates using the project's angle and likeness checks without editing pixels."""
import sys, subprocess, time, os
from collections import Counter
from pathlib import Path
import numpy as np
sys.path.insert(0,'tools/art37')
from plan import save,read,sha,zone
b=Path('build/art55')
d=Path('docs/verification/art55')
sys.path.insert(0,'tools/turn25')
import alignment,scan
scan.known.clear()
base=read(Path('docs/verification/art37/base.json'))
def evaluate(p):
    h=sha(p)
    u=b/'poses'/f'{h}.json'
    v=b/'vectors'/f'{h}.npy'
    if not (u.exists() and v.exists()):
        if scan.score(p)[0] is None:return None,None
        pose=scan.known[h]
        save(u,pose)
        np.save(v,alignment.feature(p,dict(sha=h,pose=pose)))
    return read(u),np.load(v)
def run():
    for x in ('vectors','poses','scores'):(b/x).mkdir(exist_ok=True)
    subprocess.run(["node","tools/art55/crop.cjs"], check=True)
    for file in sorted((b/'cuts').glob('*.json')):
        dst=b/'scores'/file.name
        if dst.exists():continue
        plan=read(file)
        assert plan['sha']==sha(b/'raw'/(file.stem+'.png'))
        if 'error' in plan:print('layout error',file);save(dst,{});continue
        results=plan['cells']
        for key,t in results.items():
            if 'reason' in t:continue
            r=base[str(t['id'])]
            p=b/'chips'/f'{key}.webp'
            assert sha(p)==t['sha']
            obj=b/'old'/f"{t['id']}.webp"
            vec=np.load(b/'matrix.npy',mmap_mode='r')[t['id']]
            pose,f=evaluate(p)
            if not pose:
                t['reason']='detection'
                continue
            a=alignment.aligned(pose)
            x,y=float(a[0]),float(a[1])
            if r['mirror']:x=-x
            sim=float(f@vec)
            t.update(yaw=x,pitch=y,direction=zone(x,y),match=round(sim,6),passes=sum(map(bool,pose)),
                eye=round(a[6],5),chin=round(a[10],5),span=round(a[13]-a[11],5))
            why=[]
            if abs(x)>25 or not -10<y<=16 or (abs(x)<10 and y>0):why.append('angle')
            if t['gap']/t['side']<.047:why.append('edge')
            if sim<.55:why.append('match')
            if why:t['reason']='+'.join(why)
        save(dst,results)
        print(file.stem,Counter(t.get('reason','ok') for t in results.values()), flush=True)
if __name__=='__main__':
    try:
        while True:
            run()
            if '--watch' not in sys.argv or (b/'stop').exists():break
            time.sleep(8)
    finally:scan.model.detector.close()

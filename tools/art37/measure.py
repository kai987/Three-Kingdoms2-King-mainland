"""Offline pose and likeness checks on the actual encoded files."""
import sys, subprocess
from collections import Counter
import numpy as np
from plan import b,d,save,read,sha,zone
sys.path.insert(0,'tools/turn25')
import alignment,scan
base=read(d/'base.json')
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
    for file in sorted((b/'cuts').glob('*.json')):
        dst=b/'scores'/file.name
        if dst.exists():continue
        plan=read(file)
        assert plan['sha']==sha(b/'raw'/(file.stem+'.png'))
        if 'error' in plan:print('layout error',file);continue
        results=plan['cells']
        for key,t in results.items():
            if 'reason' in t:continue
            r=base[str(t['id'])]
            p=b/'chips'/f'{key}.webp'
            assert sha(p)==t['sha']
            obj=b/'old'/str(t['id'])
            if not obj.exists():
                obj.parent.mkdir(exist_ok=True)
                obj.write_bytes(subprocess.check_output(['git','show','24f7a1bdc18b4fa65e2ce7fc0e1d053da56f791c:game/'+r['path']]))
            assert sha(obj)==r['sha']
            old,vec=evaluate(obj)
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
            if t['gap']/t['side']<.018:why.append('edge')
            if sim<.55:why.append('match')
            if why:t['reason']='+'.join(why)
        save(dst,results)
        print(file.stem,Counter(t.get('reason','ok') for t in results.values()), flush=True)
if __name__=='__main__':
    try:run()
    finally:scan.model.detector.close()

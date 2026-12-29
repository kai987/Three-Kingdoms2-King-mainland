"""Read-only measurements of old and new encoded portraits. Run after the atlas plan."""
import sys, subprocess, time, json, hashlib
from collections import Counter
from pathlib import Path
import cv2
import numpy as np
sys.path.insert(0,'tools/turn25')
import alignment,scan
scan.known.clear()
b=Path('build/art56')
d=Path('docs/verification/art56')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def read(f):return json.loads(f.read_text())
def save(f,data):
    tmp=f.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False)+'\n')
    tmp.replace(f)
base=read(d/'base.json')
def measure(p,h,home,ochre=False):
    assert sha(p)==h
    u=b/'poses'/f'{h}.json'
    v=b/'vectors'/f'{h}.npy'
    if not (u.exists() and v.exists()):
        if scan.score(p)[0] is None:return None,None
        pose=scan.known[h]
        save(u,pose)
        np.save(v,alignment.feature(p,dict(sha=h,pose=pose)))
    pose=read(u)
    a=alignment.aligned(pose)
    x,y=map(float,a[:2])
    z=('L' if x<=-10 else 'R' if x>=10 else 'F')+('U' if y>=10 else '')
    img=cv2.imread(str(p))
    assert img.shape==(274,274,3)
    gray=cv2.imread(str(p),0)[:,42:-42]
    mask=((gray>59)|(gray<12)) if home else (gray<(129 if ochre else 165))
    gap=int(np.argmax(mask.sum(axis=1)>=4))
    # Sage separator has a green cast quite different from hair or cloth.
    blue,green,red=cv2.split(img.astype('int16'))
    guard=(green-red>9)&(green>54)&(green<128)&(np.abs(green-blue)<14)
    edge=int(max(guard[0].sum(),guard[-1].sum(),guard[:,0].sum(),guard[:,-1].sum()))
    return dict(x=x,y=y,z=z,eyes=round(float(a[6])*274,2),chin=round(float(a[10])*274,2),
                gap=gap,edge=edge,passes=sum(map(bool,pose))),np.load(v)
def run(source="cuts",target="scores"):
    if source=="cuts":subprocess.run(['node','tools/art56/crop.cjs'],check=True)
    for file in sorted((b/source).glob('*.json')):
        dst=b/target/file.name
        if dst.exists():continue
        plan=read(file)
        assert plan['sha']==sha(b/'raw'/(file.stem+'.png'))
        if 'error' in plan:print('layout error',file);save(dst,{});continue
        results=plan['cells']
        for key,t in results.items():
            if 'reason' in t:continue
            who=t['id']
            r=base[who]
            home=r['pool']=='home'
            p=b/'chips'/f'{key}.webp'
            pose,f=measure(p,t['sha'],home,t.get('ochre',False))
            if not pose:
                t['reason']='detection'
                continue
            old,vec=measure(b/'old'/f'{who}.webp',r['h'],home)
            sim=float(f@vec)
            t.update(pose,match=round(sim,6),drift={k:round(abs(pose[k]-old[k]),5) for k in ['x','y','gap','eyes','chin']})
            why=[]
            x,y=pose['x'],pose['y']
            if abs(x)>25 or not -10<y<=16 or (abs(x)<10 and y>0):why.append('angle')
            if pose['z']!=r['z']:why.append('zone')
            if pose['passes']!=2:why.append('partial')
            if not 14<=pose['gap']<=27:why.append('gap')
            if not .48*274<=pose['chin']<=.80*274:why.append('chin')
            if pose['edge']>90:why.append('edge')
            if sim<.55:why.append('match')
            if why:t['reason']='+'.join(why)
        save(dst,results)
        print(file.stem,Counter(t.get('reason','ok') for t in results.values()),flush=True)
if __name__=='__main__':
    try:
        while True:
            run()
            if '--watch' not in sys.argv or (b/'stop').exists():break
            time.sleep(6)
    finally:scan.model.detector.close()

"""Audit candidate WebPs, or verify the full game against the signed-off selection."""
import sys,json,hashlib
from pathlib import Path
import numpy as np
sys.path.insert(0,'tools/turn25')
import alignment,scan
scan.known.clear()
D=Path('docs/verification/art39')
B=Path('build/art39')
def read(p):return json.loads(p.read_text())
def put(p,data):p.write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
plan=read(D/'plan.json')
rows=list(read(D.parent/'art37/base.json').values())
prior=read(D.parent/'art37/installed.json')
old=[prior.get('/'+r['path'],r)['sha'] for r in rows]
pairs=read(D.parent/'art38/scan.json')['pairs']
edges={n:pairs[n-1][:2] for n,_ in read(D.parent/'art38/review.json')['strong']}
active={n:p for n,p in edges.items() if n not in plan['kin']}
targets=set(i for p in active.values() for i in p)-set(plan['keep'])
keys={rows[i]['key'] for i in targets}
ids={i for i,r in enumerate(rows) if r['key'] in keys}
assert len(targets)==len(keys)==39 and len(ids)==42
assert set(sum(plan['pages'].values(),[]))==ids
components=[]
for a,b in active.values():
    links=[c for c in components if a in c or b in c]
    for c in links:components.remove(c)
    components.append({a,b}.union(*links))
assert all(len(c.intersection(plan['keep']))==1 for c in components)
assert not ids.intersection(i for n in plan['kin'] for i in edges[n])
def detect(file):
    x,y,h=scan.score(file)
    if x is None:return None,None
    pose=scan.known[h]
    pt=alignment.aligned(pose)
    return pt,alignment.feature(file,dict(sha=h,pose=pose))
def original():
    vectors=[]
    for i,r in enumerate(rows):
        path=Path('game')/r['path']
        if sha(path)!=old[i]:path=B/'old'/f'{i}.webp'
        assert sha(path)==old[i]
        cache=Path('build/art37/vectors')/(old[i]+'.npy')
        vectors.append(np.load(cache) if '--cache' in sys.argv and cache.exists() else detect(path)[1])
    return np.stack(vectors)
def audit():
    matrix=original()
    allcells={}
    docs={}
    for f in sorted((B/'cuts').glob('*.json')):
        data=docs[f.stem]=read(f)
        assert data['sha']==sha(B/'raw'/(f.stem+'.png'))
        for k,t in data['cells'].items():
            i=t['id']
            r=rows[i]
            path=B/'chips'/(k+'.webp')
            assert sha(path)==t['sha']
            pt,v=detect(path)
            if pt is None:
                t['fail']='undetected'
                print(k,'no landmarks')
                continue
            allcells[k]=(i,t,v)
            x,y=float(pt[0])*(-1 if r['mirror'] else 1),float(pt[1])
            t.update(yaw=x,pitch=y,eye=round(float(pt[6]),5),chin=round(float(pt[10]),5))
            fail=[]
            if abs(x)>25 or not -10<y<=16 or (abs(x)<10 and y>0):fail.append('pose')
            if float(matrix[i]@v)<.55:fail.append("continuity")
            if t["topOfHat"] is None:fail.append('unframed')
            elif not .05<=t['topOfHat']/t['side']<=.10:fail.append('headroom')
            if fail:t['fail']=fail
            t["passes"]=sum(map(bool,scan.known[t["sha"]]))
            if i not in ids:
                t["identity"]=round(float(matrix[i]@v),6)
                print(k,r["name"],round(x,2),round(y,2),fail,t["identity"])
                continue
            sim=matrix@v
            peers=next(c for c in components if any(rows[j]['key']==r['key'] for j in c))
            root=next(iter(peers.intersection(plan['keep'])))
            near=next(j for j in np.argsort(-sim) if rows[j]['key']!=r['key'])
            print(k,r['name'],f'{x:5.1f} {y:5.1f}',('!' if 'pose' in fail else ' '),f'{sim[root]:.3f}',rows[root]['name'],rows[near]['name'],f'{sim[near]:.3f}',flush=True)
    put(B/'scan.json',docs)
    return matrix,allcells,docs
if __name__=='__main__':
    try:audit()
    finally:scan.model.detector.close()

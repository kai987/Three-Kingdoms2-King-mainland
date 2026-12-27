"""Audit artwork independently of gameplay. Compare same-group clerks and named characters."""
from pathlib import Path
from collections import defaultdict,Counter
import numpy as np
import json,hashlib,sys
b=Path('build/turn25')
d=Path('docs/verification/turn25')
before=json.loads((d/'before.json').read_text())
active=json.loads((d/'selected.json').read_text())
def routes():
    return ['sheets','pitch']+sorted(f.stem for f in d.glob('retry*.json'))

def alternatives():
    scores=defaultdict(list)
    for f in routes():
        for k in json.loads((d/(f+'.json')).read_text()):
            if (b/(k+'.json')).exists():
                for path,row in json.loads((b/(k+'.json')).read_text()).items():
                    scores[path].append(row)
    return scores

def inspect():
    choices=d/'choice.json'
    chosen=json.loads(choices.read_text()) if choices.exists() else {}
    scores={}
    for path,rows in alternatives().items():
        if path in chosen:
            scores[path]=next(r for r in rows if r[0]==chosen[path])
        else:
            scores[path]=next((r for r in reversed(rows) if valid(*r[1:3])),rows[0])
    return scores

def valid(x,y):
    return x is not None and abs(x)<=25 and -10<y<=16
def check(scores):
    unfinished=[]
    rejected=[]
    counts=defaultdict(Counter)
    for p,(kind,x,y,h,side,m) in before.items():
        if p in scores:
            key,x,y,h,_=scores[p]
            if not valid(x,y):rejected.append((key,p,x,y))
        elif not valid(x,y):
            unfinished.append(p)
        if kind=='local' and Path(p).stem not in active:continue
        counts[kind][4+(x>=10)-(x<=-10)+3*((y<=-10)-(y>=10)) if x!=None else -1]+=1
    print('Redrawn',len(scores),'unfinished',len(unfinished),'failed',len(rejected))
    print(counts['officer'],counts['local'])
    print('Reroll',[(k,round(x or 0,1),round(y or 0,1)) for k,_,x,y in rejected])
    return rejected

def compare_people(scores):
    from alignment import feature
    data=json.loads((b/'angles.json').read_text())
    save=b/'aligned.npz'
    cache=dict(np.load(save)) if save.exists() else {}
    def vector(file,h):
        if h not in cache:cache[h]=feature(Path(file),dict(sha=h,pose=data[h]))
        return cache[h]
    cohorts=defaultdict(list)
    retention={}
    for file,(kind,x,y,h,side,m) in before.items():
        k=Path(file).stem
        if kind=='local':
            if k not in active:continue
            group=k.split('-')[1]
        elif kind in ('north','world','court/people'):continue
        else:group='kin' if kind=='kin' else 'officers'
        if file in scores:
            key,_,_,hnew,_=scores[file]
            new=vector(b/'tiles'/(key+'.webp'),hnew)
            origin=b/'input'/file
            assert hashlib.sha256(origin.read_bytes()).hexdigest()==h
            retention[file]=round(float(new@vector(origin,h)),5)
        else:new=vector(file,h)
        cohorts[group].append((file,k,new))
    np.savez(save,**cache)
    report={}
    for cohort,items in cohorts.items():
        v=np.stack([r[2] for r in items])
        sims=np.triu(v@v.T,1)
        pairs=[]
        for i,j in zip(*np.where(sims>=.85)):
            if items[i][1]==items[j][1]:continue
            a,c=items[i][0],items[j][0]
            pairs.append([a,c,round(float(sims[i,j]),6)])
        if pairs: report[cohort]=pairs
    print('Review',sum(len(v) for v in report.values()),'pairs',Counter({k:len(v) for k,v in report.items()}))
    (b/'near.json').write_text(json.dumps(report,indent=2)+'\n')
    (b/'same.json').write_text(json.dumps(retention,indent=2)+'\n')
if __name__=='__main__':
    scores=inspect()
    check(scores)
    if '--similarity' in sys.argv:compare_people(scores)

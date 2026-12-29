"""Freeze the six distinct men and women per culture, then fit exposure to officer poses."""
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import lil_matrix
import shutil, sys
from pools import base, build, candidates

assets=Path('game/assets/frontier')
slots = ((1,2,3,6,7,8),(4,5,9,10,11,12))
def source(key):
    return (assets if key.startswith('local-') else build/'tiles') / (key+'.webp')

def features(people):
    import os
    os.environ['TK2_PORTRAITS']='520'
    sys.path.insert(0,'tools/map-519')
    import compare
    known = json.loads((build/'angles.json').read_text())
    vectors=build/'vectors.npz'
    cache=dict(np.load(vectors)) if vectors.exists() else {}
    for group in people.values():
        for k,z,x,y,h in group:
            if h not in cache:
                cache[h]=compare.descriptor(source(k),dict(sha=h,pose=known[h]))
    np.savez(vectors,**cache)
    return cache

def refine(rows, faces, vectors):
    """Use spare paintings for near matches across cultures. Never displace a retained file."""
    indices = [(group,i) for group,pool in rows.items() for i in range(len(pool))]
    array = np.stack([vectors[rows[g][i][-1]] for g,i in indices])
    similarity = array @ array.T
    np.fill_diagonal(similarity,0)
    changes = []
    for index in np.argsort(-similarity.max(axis=1),kind='stable'):
        group,i = indices[index]
        original = rows[group][i]
        peak = float(similarity[index].max())
        if peak < .85 or original[0].startswith('local-'):
            continue
        options = []
        for candidate in faces[group]:
            if candidate in rows[group] or candidate[0].startswith('local-'):
                continue
            scores = array @ vectors[candidate[-1]]
            scores[index] = 0
            if scores.max() < .85:
                options.append(((candidate[1]!=original[1], float(scores.max()),candidate[0]), candidate, scores))
        if options:
            rank, candidate, scores = min(options,key=lambda option:option[0])
            changes.append([original[0],candidate[0],round(peak,6),round(rank[1],6)])
            rows[group][i] = candidate
            array[index] = vectors[candidate[-1]]
            similarity[index,:] = similarity[:,index] = scores
    (base/'review.json').write_text(json.dumps(changes,indent=2)+'\n')


def select():
    faces=candidates()
    vectors=features(faces)
    rows={}
    missing=[]
    clans=sorted({c for c,_ in faces})
    for c in clans:
        for g in (0,1):
            people=faces[c,g]
            def cost(subset):
                same=sum(float(vectors[a[-1]]@vectors[b[-1]])>=.85 for a,b in combinations(subset,2))
                zones=set(r[1] for r in subset)
                diversity=len(zones&{3,4,5})*2+len(zones&{0,1,2})
                return (same,-diversity, sum(not r[0].startswith('local-') for r in subset),
                        sum(abs(r[3]) for r in subset))
            best=min(combinations(people,min(len(people),6)),key=cost)
            clashes=[(a[0],b[0],round(float(vectors[a[-1]]@vectors[b[-1]]),4))
                     for a,b in combinations(best,2) if float(vectors[a[-1]]@vectors[b[-1]])>=.85]
            if len(best)<6 or clashes:
                missing.append([c,g,6-len(best),clashes,[p[1] for p in best]])
            rows[c,g]=list(best)
    (build/'gaps.json').write_text(json.dumps(missing))
    print('Missing:',sum(v[2] for v in missing),'clashes:',sum(len(v[3]) for v in missing))
    print('By sex:',[Counter(r[1] for (c,s),v in rows.items() if g==s for r in v) for g in (0,1)])
    if missing:
        raise ValueError('Review undersized or visually similar pools in gaps.json')
    refine(rows,faces,vectors)
    fit(clans,rows)

def balance(groups):
    # Minimise squared departure from equiprobable faces via piecewise linear
    # tangents. Constraints preserve 100% per locale and exact global quotas.
    officers=json.loads((base/'officers.json').read_text())
    counts=Counter(row[0] for row in officers.values())
    n=len(groups)
    quota=[round(counts[i]*10000*n/len(officers)) for i in range(6)]
    quota[4]+=10000*n-sum(quota)
    zones=[r[1] for group in groups for r in group]
    k=len(zones)
    A=lil_matrix((n+6,k*2))
    for j,z in enumerate(zones):
        A[j//6,j]=1
        A[n+z,j]=1
    target=[10000]*n+quota
    for low,high in [(600,3000),(400,3600),(200,4300)]:
        # A small regularisation term discourages needless extremes.
        steps=np.arange(low,high+100,100)
        B=lil_matrix((k*len(steps),k*2))
        for i,step in enumerate(steps):
            ix=np.arange(k)
            B[i*k+ix,ix]=2*(step-10000/6)
            B[i*k+ix,k+ix]=-1
        upper=np.repeat(steps**2-(10000/6)**2,k)
        result=linprog(np.r_[np.zeros(k),np.ones(k)],B.tocsr(),upper,A.tocsr(),target,
                       bounds=[(low,high)]*k+[(0,None)]*k)
        if result.success:
            v=np.rint(result.x[:k]).astype(int).reshape(n,6)
            for row in v:row[row.argmax()]+=10000-int(row.sum())
            return v.tolist()
    raise ValueError(('Unavailable pose', Counter(zones),quota))

def fit(clans,rows):
    report={}
    weights={}
    for g in (0,1):
        mass=balance([rows[c,g] for c in clans])
        totals=Counter()
        for c,probs in zip(clans,mass):
            slots_left=list(slots[g])
            ordered={}
            for r,w in zip(rows[c,g],probs):
                if r[0].startswith('local-'):
                    i=int(r[0].split('-')[-1])
                    slots_left.remove(i)
                    ordered[i]=(r,w)
            for r,w in zip(rows[c,g],probs):
                if not r[0].startswith('local-'):
                    ordered[slots_left.pop(0)]=(r,w)
            pool=[]
            for i in slots[g]:
                (key,z,x,y,h),w=ordered[i]
                j=i if not (i<=5 and c not in ('ujjain','paithan','vijayapuri') and not key.startswith('local-')) else i+12
                face=f'local-{c}-{j}'
                if not key.startswith('local-'):
                    shutil.copyfile(source(key),assets/(face+'.webp'))
                report[face]=[key, z,x,y,h,w]
                totals[z]+=w
                pool.append((j,w))
            weights.setdefault(c,[]).append(tuple(pool))
        print('gender',g,'basis points',sorted(totals.items()))
    assert len(report)==len(set(v[4] for v in report.values()))==732
    (base/'selected.json').write_text(json.dumps(report,separators=(', ',': ')).replace('], ','],\n')+'\n')
    with Path('source/remake/local_portrait_data.py').open('w') as f:
        print('"""Generated by tools/frontier-clerks/choose.py. Each sex lists (file slot, basis points)."""',file=f)
        print('WEIGHTS = {',file=f)
        for c,v in weights.items():
            print(f'    {c!r}: ({v[0]},\n'+ ' '*(len(c)+9)+f'{v[1]}),',file=f)
        print('}',file=f)

if __name__=='__main__':
    select()

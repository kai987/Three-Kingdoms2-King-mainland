"""Choose redraws on the threshold graph. Do not match two costumes of the same person."""
from pathlib import Path
import numpy as np
from collections import Counter
import json
b=Path('build/m520')
d=Path('docs/verification/map-520')
def rows(path):
    return list(map(json.loads,path.read_text().splitlines()))
base=rows(d/'baseline.jsonl')
before=np.load(b/'before.npy')
assert before.shape==(1224,128)
women={r['num'] for r in base if r['review'] in ('women','additional')}
def pairs(v):
    a=np.triu(v@v.T,1)
    return [(int(i),int(j),float(a[i,j])) for i,j in np.argwhere(a>=.85) if base[i]['id']!=base[j]['id']]
def weight(i):
    r=base[i]
    return (12 if 1098<=i<1130 or i<16 else 3 if i<64 or r['width']>=400 else 1.7 if r['width']>=300 else 1)
def cover():
    edges=pairs(before)
    todo=edges.copy()
    fixed={i for group in ['w01','w02'] for i in json.loads((d/'sheets.json').read_text())[group]['ids']}
    assert len(fixed)==25 and fixed<=women
    ids=sorted(fixed|{i for i,j,x in edges if j>=1220})
    while todo:
        todo=[e for e in todo if not set(e[:2]).intersection(ids)]
        if not todo:break
        degree=Counter(j for i,k,_ in todo for j in (i,k))
        ids.append(max(degree,key=lambda i:(degree[i]/weight(i),degree[i],-i)))
    for i in ids[::-1]:
        if i not in fixed and all(j in ids and j!=i or k in ids and k!=i for j,k,x in edges if i in (j,k)):
            ids.remove(i)
    assert all(i in ids or j in ids for i,j,x in edges) and max(ids)<1220
    return sorted(ids)
if __name__=='__main__':
    ids=cover()
    print(len(ids),Counter(base[i]['width'] for i in ids))
    print(' '.join(str(i)+base[i]['name'] for i in ids))
    (d/'targets.json').write_text(json.dumps(ids)+'\n')

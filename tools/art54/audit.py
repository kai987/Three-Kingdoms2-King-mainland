"""Check likeness across distinct characters and continuity between ages."""
import json
import sys
from pathlib import Path
import numpy as np
from evaluate import b, d, evaluate, base, save, scan
from subprocess import check_output

def main():
    chosen=json.loads(check_output(['node','-e',
        "console.log(JSON.stringify(require('./tools/art54/results.cjs').collect().selected))"]))
    keys=sorted(map(int,chosen))
    if '--partial' not in sys.argv:assert len(keys)==1121
    vectors=[]
    for i in range(len(base)):
        result=chosen.get(str(i))
        if result:
            v=np.load(b/'vectors'/(result['sha']+'.npy'))
        else:
            _,v=evaluate(Path('game')/base[str(i)]['path'])
        assert v is not None, i
        vectors.append(v)
    matrix=np.stack(vectors)
    checked=0
    same=[]
    pairs=[]
    winning=set(keys)
    for i in keys:
        scores=matrix@matrix[i]
        for j,x in enumerate(scores):
            if (j in winning and j<=i):continue
            if base[str(i)]['key']==base[str(j)]['key']:
                same.append([i,j,round(float(x),6)])
            else:
                checked+=1
                if x>=.85:pairs.append([i,j,round(float(x),6)])
    path=b/'audit.json' if '--partial' in sys.argv else d/'audit.json'
    report={'measured':len(vectors),'updated':len(keys),'checked':checked,'review':pairs,'same':same}
    if '--partial' in sys.argv or '--record' in sys.argv:save(path,report)
    else:assert json.loads(path.read_text())==report
    print('measured',len(vectors),'new',len(keys),'pairs',checked,'flagged',len(pairs),'ages',len(same))
    print('closest',sorted(pairs,key=lambda t:-t[2])[:10],'ages',sorted(same,key=lambda t:t[2])[:5])
if __name__=='__main__':
    try:main()
    finally:scan.model.detector.close()

"""Compare identity across costume and age versions and across unrelated officers."""
from collect import collect,base,b,d,save,sha
from collections import defaultdict
import numpy as np
import runpy
module=runpy.run_path('tools/art37/measure.py')
evaluate,scan=module['evaluate'],module['scan']
from pathlib import Path
try:
    _,best,_=collect()
    variants=defaultdict(list)
    features={}
    for i,r in base.items():
        key=int(i)
        if key in best:
            t=best[key]
            orig=np.load(b/'vectors'/(r['sha']+'.npy'))
            new=np.load(b/'vectors'/(t['sha']+'.npy'))
        elif r['advice']=='暂留':
            p=Path('game')/r['path']
            assert sha(p)==r['sha']
            _,orig=evaluate(p)
            new=orig
        else:continue
        variants[r['key']].append(key)
        features[key]=[orig,new]
    def score(i,j,n):return round(float(features[i][n]@features[j][n]),5)
    pairs=[]
    for who,group in variants.items():
        for pos,k in enumerate(group):
            for v in group[:pos]:
                pairs.append([who,k,v,score(k,v,0),score(k,v,1)])
    keys=list(features)
    vec=np.array([features[k][1] for k in keys])
    left,right=np.where(np.triu(vec@vec.T,1)>=.85)
    others=[[keys[i],keys[j],score(keys[i],keys[j],0),score(keys[i],keys[j],1)] for i,j in zip(left,right) if base[str(keys[i])]['key']!=base[str(keys[j])]['key']]
    save(b/'compare.json',dict(same=pairs,other=others))
    print('same',len(pairs),'other',len(others))
    print('largest drops',sorted(pairs,key=lambda r:r[4]-r[3])[:5])
    print('closest',sorted(others,key=lambda r:-r[3])[:5])
finally:scan.model.detector.close()

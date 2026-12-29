"""Recompute the closest other person for each selected version for visual review."""
from pathlib import Path
import numpy as np, json
b=Path('build/art55')
read=lambda p:json.loads(p.read_text())
selected=read(b/'selection.json')['selected']
keys=np.array([r['key'] for r in read(Path('docs/verification/art37/base.json')).values()])
mat=np.load(b/'matrix.npy')
for k,r in selected.items():mat[int(k)]=np.load(b/'vectors'/(r['sha']+'.npy'))
result=[]
for k in selected:
    i=int(k)
    scores=mat@mat[i]
    scores[keys==keys[i]]=-1
    j=int(scores.argmax())
    result.append([i,j,round(float(scores[j]),6)])
result.sort(key=lambda r:-r[2])
(b/'near.json').write_text(json.dumps(result))
print('Top 5',result[:5])

"""Read only. Measure final WebP poses using the same two-pass 5.20 model as turn25."""
import json, sys
from pathlib import Path
sys.path.insert(0,'tools/turn25')
import scan

b=Path('build/art31')
source=json.loads((b/'boxes.json').read_text())
poses={}
cache=b/'measured.json'
if cache.exists():scan.known.update(json.loads(cache.read_text()))
def valid(x,y):
    return x is not None and abs(x)<=25 and -10<y<=16
for key,info in source.items():
    path=b/'pack'/(key+'.webp')
    x,y,digest=scan.score(path)
    poses[key]=[x,y,digest]
    if not valid(x,y) or len(info)>6:print(key,info[:2],x,y)
(b/'poses.json').write_text(json.dumps(poses).replace('], ','],\n')+'\n')
print('New',len(poses),'outside',sum(not valid(*p[:2]) for p in poses.values()))
# Non-shipped model cache, keyed on webp digests.
(b/'measured.json').write_text(json.dumps({v[2]:scan.known[v[2]] for v in poses.values()}))

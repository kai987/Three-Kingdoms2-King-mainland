"""Measure unedited works before fitting ceremonial trim or picking crops."""
from pathlib import Path
import hashlib,json,sys
sys.path.insert(0,'tools/turn25')
import scan,alignment
root=Path('build/art46')
f=root/'raw.json'
rows=json.loads((root/'roster.json').read_text())
out=json.loads(f.read_text()) if f.is_file() else {}
scan.known.clear()
for p in sorted((root/'input').glob('*.png')):
    i=p.stem.rstrip('b')
    if i not in rows or p.stem in out and out[p.stem].get('sha')==hashlib.sha256(p.read_bytes()).hexdigest():
        continue
    r=rows[i]
    x,y,h=scan.score(p,r['mirror'])
    if x is None: out[p.stem]=dict(sha=h,ok=False)
    else:
        a=alignment.aligned(scan.known[h])
        x,y=float(a[0])*(-1 if r['mirror'] else 1),float(a[1])
        out[p.stem]=dict(sha=h,yaw=x,pitch=y,eye=float(a[6]),chin=float(a[10]),ok=bool(abs(x)<=25 and -10<y<=16 and (abs(x)>=10 or y<=0)))
    f.write_text(json.dumps(out,indent=2)+'\n')
scan.model.detector.close()
print(len(out),'measured',[(k,round(v.get('yaw',0),1),round(v.get('pitch',0),1)) for k,v in out.items() if not v['ok'] and not any(k2.startswith(k) and v2['ok'] for k2,v2 in out.items())])

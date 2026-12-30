"""Preflight the actual compressed artwork before installation."""
import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,'tools/turn25')
import scan, alignment
scan.known.clear()
root=Path('build/art46')
roster=json.loads((root/'roster.json').read_text())
f=root/'work.json'
out=json.loads(f.read_text()) if f.exists() else {}
for p in sorted((root/'work').glob('*.webp')):
    i=p.stem
    if i in out and out[i]['sha']==hashlib.sha256(p.read_bytes()).hexdigest():continue
    x,y,h=scan.score(p,roster[i]['mirror'])
    if x is None:
        out[i]=dict(sha=h,ok=False)
        continue
    avg=alignment.aligned(scan.known[h])
    x=float(avg[0])*(-1 if roster[i]['mirror'] else 1)
    y=float(avg[1])
    out[i]=dict(sha=h,x=x,y=y,ok=bool(abs(x)<=25 and -10<y<=16 and (abs(x)>=10 or y<=0)))
f.write_text(json.dumps(out,indent=2)+'\n')
scan.model.detector.close()
print('review',len(out),[(i,round(v.get('x',0),2),round(v.get('y',0),2)) for i,v in out.items() if not v['ok']])

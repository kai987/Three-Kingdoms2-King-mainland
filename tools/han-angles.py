"""Use the unchanged turn25 direct and mirrored landmark audit."""
from pathlib import Path
import sys,json
sys.path.insert(0,'tools/turn25')
import scan
D=Path('docs/verification/han-autonomy')
data={}
for r in json.loads((D/'art.json').read_text()):
    key=r['id']
    x,y,h=scan.score(Path('game/assets/officers',key+'.webp'))
    assert h==r['webp']
    ok=x is not None and abs(x)<=25 and -10<y<=16 and (abs(x)>=10 or y<=0)
    print(key,x,y,'ok' if ok else 'REVIEW')
    data[key]=dict(yaw=x,pitch=y,sha256=h,accepted=ok,views=scan.known[h])
scan.model.detector.close()
(D/'angles.json').write_text(json.dumps(data,indent=1)+'\n')
assert len(data)==24 and all(row['accepted'] for row in data.values())
assert sum(row['yaw']<=-10 for row in data.values())==6
assert sum(row['yaw']>=10 for row in data.values())==12

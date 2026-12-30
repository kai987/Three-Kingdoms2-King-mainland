# Cover downward three-quarter portraits. Fill the unused side slots first.
import json
from pathlib import Path
d=Path('docs/verification/map-517')
plan=json.loads((d/'sheets.json').read_text())
roles=json.loads((d/'roles.json').read_text())
base=[json.loads(s) for s in (d/'baseline.jsonl').read_text().splitlines()]
used={v for k,row in plan.items() if not k.startswith('e') for v in row['ids']}
def up(r):
    poses=[p for p in r['pose'] if p]
    return sum(p[1] for p in poses)/len(poses)>10
pool=[p['num'] for p in base if 'p12'<=p['group']<='p35' and p['group']!='p22' and (p['num'] not in used or not up(p)) and all(p['num'] not in plan[k]['ids'] for k in ['s01','s02'])]
pool.sort(key=lambda j:(roles[j]['kind']=='up',roles[j]['w']-roles[j]['i'],roles[j]['t']))
print(len(pool))
for i,mode in enumerate(['lowSide','lowSide']):
    cells=pool[i*36:(i+1)*36]
    if len(cells)==36:plan['e0'+str(i+1)]=dict(mode=mode,ids=cells,n=6)
# A closer view for the two rulers and two Jiangdong commanders.
plan['l01']=dict(mode='leaders',ids=[1098,1099,8,1142],n=2)
(d/'sheets.json').write_text(json.dumps(plan,indent=1)+'\n')

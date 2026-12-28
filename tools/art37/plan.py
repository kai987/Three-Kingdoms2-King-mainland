"""Freeze the prior audit and group portraits with the same pose correction."""
from pathlib import Path
import json,hashlib,collections
b=Path('build/art37')
d=Path('docs/verification/art37')
def read(p):return json.loads(p.read_text())
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=1)+'\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def zone(x,y):
    return 'F' if abs(x)<10 else ('R' if x>0 else 'L')+('U' if y>=10 else '')
if __name__=='__main__':
    source=Path('build/art31/local/source-a87')
    rows=read(source/'summary.json')
    current=read(source/'angles.json')
    bank={}
    for r in rows:
        if r['ar']: continue
        p='game/'+r['path']
        assert sha(Path(p))==r['sha']
        k=r['i']
        bank[k]={j:r[j] for j in ('name','key','look','group','out','src','path','yaw','pitch','mirror','advice','edge','sha')}
        bank[k].update(chin=current[p]['chin'],eye=current[p]['eye'],direction=zone(r['yaw']*(-1 if r['mirror'] else 1),r['pitch']))
    assert len(bank)==1316
    save(d/'base.json',bank)
    pages={}
    for letter,size in [('a',4),('b',3),('c',2),('d',1)]:
        def grid(i):
            r=bank[i]
            if r['group'] in ['royal','mainRoyal','laterRoyal']:return 1
            return 4 if r['out']<=306 else 3 if r['out']<=410 else 2 if r['out']<=622 else 1
        ids=[i for i,r in bank.items() if r['advice']!='暂留' and grid(i)==size]
        ids.sort(key=lambda i: (bank[i]['direction']!='F',bank[i]['direction'].endswith('U'),abs(bank[i]['yaw'])>21,bank[i]['key'],i))
        for k in range(0,len(ids),size**2):
            page=ids[k:k+size**2]
            pages[f'{letter}{k//(size**2)+1:03}']=dict(grid=size,ids=page)
    assert sorted(i for p in pages.values() for i in p['ids'])==[i for i,r in bank.items() if r['advice']!='暂留']
    print(collections.Counter(k[0] for k in pages))
    save(d/'first.json',pages)

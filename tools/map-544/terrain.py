"""Select panels touched by dated roads or by corrected quays, incl. apron and bleed."""
import json, math, sys, subprocess
from pathlib import Path

work=Path('build/route-art')
def data(p):
    return json.loads(p.read_text().split('GameGISData=')[1].strip()[:-1])

new=data(Path('game/map-gis-data.js'))
old=data(work/'survey-before.js')
fixed=set.intersection(*(set(e['roads']) for e in new['dates'].values()))
changed=set()
def include(x,y):
    for a in (x-6,x+6):
        for b in (y-6,y+6):
            assert 0<=a<1872 and 0<=b<1800
            changed.add((int(b//150)+2)*14+int(a//156)+2)
for i,(a,b) in enumerate(zip(old['roads'],new['roads'])):
    if a==b and i in fixed:continue
    for _,_,p,link in (a,b):
        for _,ps in [*p,(0,link)]:
            for x,y in ps:include(x,y)
for g in (old,new):
    for _,span,links in g['ferries']:
        for ps in [span,*links]:
            for x,y in ps:include(x,y)
order=sorted(changed,key=lambda n:(n!=79,n))
print(len(order),order,flush=True)
(work/'tiles.txt').write_text(' '.join(map(str,order)))
if '--render' in sys.argv:
    subprocess.run([sys.executable,'-B','tools/map-512/reserve.py','--permanent'],check=True)
    subprocess.run([sys.executable,'-B','tools/map-512/compile.py'],check=True)
    for n in order:
        subprocess.run(['build/m512/core',str(n)],check=True)

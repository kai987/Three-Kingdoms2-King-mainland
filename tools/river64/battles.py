"""Replace only affected 5.31 samples. Retain historical terrain keys and board order."""
import subprocess
from basin import np, WORK, X,Y, BASE,Path, rio,SITE,previous,json

path=Path('tools/map-531/relief.npz')
samples=dict(np.load(path))
height=np.memmap('build/m507/height.bin','<i2','r',shape=(4200,4368))
shore=np.memmap(WORK/'shore.raw','<i2','r',shape=(16800,17472))
data=json.loads(subprocess.check_output(['node','tools/map-531/sites.cjs']))
v,u=np.mgrid[-9:10,-15:16]
with rio.open(SITE) as ds:
    changed=ds.read(1)!=previous()
delta=np.zeros(shore.shape,dtype=bool)
delta[(Y+300)*8:(Y+300)*8+changed.shape[0],(X+312)*8:(X+312)*8+changed.shape[1]]=changed
for key,row in data['locations'].items():
    x,y=row['xy']
    if not (1020<x<1190 and 290<y<440):continue
    i=((x+312+1.5*u)*8).astype(int)
    j=((y+300+1.5*v)*8).astype(int)
    taps=[(j+dy,i+dx) for dy in (-4,0,4) for dx in (-4,0,4)]
    mask=np.logical_or.reduce([delta[a,b] for a,b in taps])
    if key=='1104.94,357.36': mask[:]=True
    if not mask.any():continue
    cover=sum((shore[a,b]>0).astype(int) for a,b in taps)
    if key not in samples:samples[key]=np.stack([height[j//4,i//4],cover]).astype('<i2')
    samples[key][1,mask]=cover[mask]
    print(key,int(mask.sum()))
np.savez_compressed(path,**samples)
subprocess.run(['python3','tools/map-531/build.py'],check=True)
board='game/config/battle-survey.json'
old=json.loads(subprocess.check_output(['git','show',BASE+':'+board]))
new=json.loads(Path(board).read_text())
assert old['dates']==new['dates']

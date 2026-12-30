"""Bake terrain samples, road cells and inbound bearings. No RNG at runtime."""
import json, subprocess, sys
from pathlib import Path
import numpy as np
data=json.loads(subprocess.check_output(['node','tools/map-531/sites.cjs']))
keyfile=Path('tools/map-531/relief.npz')
if '--sample' in sys.argv:
    height=np.memmap('build/m507/height.bin','<i2','r',shape=(4200,4368))
    water=np.memmap('build/m510/shore.raw','<i2','r',shape=(16800,17472))
    old=np.memmap('build/m506/shore.raw','<i2','r',shape=(14400,14976))
    samples={}
    for key,row in data['locations'].items():
        x,y=row['xy']
        v,u=np.mgrid[-9:10,-15:16]
        i=np.clip(((x+312+1.5*u)*8).astype(int),4,17467)
        j=np.clip(((y+300+1.5*v)*8).astype(int),4,16795)
        def wet(a,b):
            return np.where((b>=2400)&(a>=2496),old[(b-2400).clip(0),(a-2496).clip(0)],water[b,a])>0
        # The centre and eight nearby points keep narrow channels.
        cover=sum(wet(i+dx,j+dy).astype(int) for dx in (-4,0,4) for dy in (-4,0,4))
        samples[key]=np.stack([height[j//4,i//4],cover]).astype('<i2')
    np.savez_compressed(keyfile,**samples)
samples=np.load(keyfile)
tiles={}
for key,row in data['locations'].items():
    z,w=samples[key]
    x,y=row['xy']
    lat=50-y/30; lon=72+x/26
    dry=lat>39 and lon<111 or lat>27 and lon<76
    climate='steppe' if lat>42 and lon<119 else 'dry' if dry else 'south' if lat<26 else 'central'
    relief=np.hypot(*np.gradient(z.astype(float)))
    v,u=np.mgrid[-9:10,-15:16]
    grove=np.sin((u+x)*.79)+np.cos((v+y)*1.03)+np.sin((u+v)*.64+x)
    grid=np.where(w>=2,3,np.where((relief>120)|(z>np.median(z)+350),4,
        np.where(grove>(1.95 if dry else .7) ,0,np.where(dry&(grove<-.4),1,2))))
    grid[9,15]=5
    tiles[key]=[climate,''.join(map(str,grid.flat))]
# Intern identical road sets and tiles across dates.
atlas={}; indices={}; boards=[]
# Append new boards only after all the old IDs have been assigned.
for generation in range(3):
    for epoch,sites in data['openings'].items():
        atlas.setdefault(epoch,{})
        for city,(key,roads,entries) in sites.items():
            tier = 2 if city in data['founded'] else int(city in data['extra'])
            if tier != generation:
                continue
            item=[key,roads,entries]
            ident=json.dumps(item,sort_keys=True)
            if ident not in indices:
                indices[ident]=len(boards)
                boards.append(item)
            atlas[epoch][city]=indices[ident]
output=json.dumps(dict(tiles=tiles,boards=boards,dates=atlas),separators=(',',':'))+'\n'
dest=Path('game/config/battle-survey.json')
if '--check' in sys.argv:assert dest.read_text()==output
else:dest.write_text(output)
print(len(tiles),'terrain samples,',len(boards),'road variants,',len(atlas),'epochs')

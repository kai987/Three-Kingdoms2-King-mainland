"""Install only the three checked additions. Leave the autumn atlas alone."""
import csv
from hashlib import sha256
from pathlib import Path
from shutil import copyfile

root = Path('build/m553')
dest = Path('game/assets/map-426')
panels = {(x,y): f'eqc-{x}-{y}' for y in range(-2,12) for x in range(-2,12)}
edges = {(key, panels[x+dx,y+dy]) for (x,y), key in panels.items()
         for dx,dy in [(1,0),(0,1)] if (x+dx,y+dy) in panels}
seasons = ('spring','summer','winter')
keys = set(panels.values()) | {'world','expanded'}
with (root/'seams.tsv').open() as f:
    seams = list(csv.reader(f,delimiter='\t'))[1:]
assert len(seams) == 1092
assert {tuple(row[:3]) for row in seams} == {(s,a,b) for s in seasons for a,b in edges}
with (root/'assets.tsv').open() as f:
    rows = list(csv.reader(f,delimiter='\t'))[1:]
assert len(rows) == 594
assert {(s,k) for s,k,*_ in rows} == {(s,k) for s in seasons for k in keys}
files = {}
for s,key,raw,checksum,size in rows:
    path = root/s/'tiles'/(key+'.webp')
    assert path.stat().st_size == int(size) and sha256(path.read_bytes()).hexdigest() == checksum
    files[dest/s/path.name] = (path,checksum)
for target,(path,checksum) in files.items():
    target.parent.mkdir(exist_ok=True)
    if not target.exists() or sha256(target.read_bytes()).hexdigest() != checksum:
        copyfile(path,target)
        assert sha256(target.read_bytes()).hexdigest() == checksum
print('Matched all',len(files),'WebP files;',sum(int(row[-1]) for row in rows),'bytes;',len(seams),'shared edges.')

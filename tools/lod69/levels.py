"""Build or independently re-decode the seasonal GIS resolutions with libwebp."""
import argparse
import csv
import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess

p = argparse.ArgumentParser()
p.add_argument('mode', choices=['build', 'verify'])
p.add_argument('binary')
p.add_argument('--jobs', type=int, default=6)
args = p.parse_args()
root = Path('game/assets/map-426')
receipts = Path('docs/verification/lod68/tiles.tsv')
sources = {r['path']:r['sha16'] for r in csv.DictReader(receipts.open(), delimiter='\t')}
for prefix in ('', 'winter/', 'spring/', 'summer/'):
    for atlas in ('expanded', 'world'):
        name = prefix + atlas + '.webp'
        sources[name] = hashlib.sha256(subprocess.check_output(
            ['git','show','ddcc1543c321f3b4d241e28197220cb702022c65:' + str(root/name)])).hexdigest()

def render(name):
    src = root / name
    assert hashlib.sha256(src.read_bytes()).hexdigest() == sources[name], name
    tile = src.name.startswith('eqc-')
    if tile:
        geometry = (2496, 2400, 16, 1)
    else:
        geometry = (6552, 6300, 6, 0) if src.stem == 'expanded' else (5616, 5400, 6, 0)
    pattern = str(root / ('d{level}' if tile else 'atlas{level}') / name)
    if args.mode == 'build':
        for level in ((4,6,12) if tile else (1,2,4)):
            Path(pattern.format(level=level)).parent.mkdir(parents=True,exist_ok=True)
    measured = subprocess.check_output([args.binary,args.mode,src,pattern,*map(str,geometry)],text=True)
    rows = []
    for line in measured.splitlines():
        level, w, h, score = line.split()
        dest = Path(pattern.format(level=level))
        data = dest.read_bytes()
        rows.append((dest.relative_to(root),w,h,len(data),float(score),hashlib.sha256(data).hexdigest(),sources[name]))
    return rows

print('path','width','height','bytes','psnr','sha256','source',sep='\t')
with ThreadPoolExecutor(max_workers=args.jobs) as pool:
    rows = []
    for batch in pool.map(render, sorted(sources)):
        for row in batch:
            print(*row,sep='\t',flush=True)
            rows.append(row)
assert len(rows) == 2376 and min(r[4] for r in rows)>=28 and sum(r[3] for r in rows)<=1050000000

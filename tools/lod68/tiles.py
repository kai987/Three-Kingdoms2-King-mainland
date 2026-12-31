"""Generate/validate the four seasonal 8 px GIS layers from the pinned 16 px tiles."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import subprocess

root = Path('game/assets/map-426')
parser = argparse.ArgumentParser()
parser.add_argument('mode', choices=['build', 'verify'])
parser.add_argument('program')
parser.add_argument('--jobs', type=int, default=5)
args = parser.parse_args()


def tile(name):
    source, dest = root / name, root / 'mid' / name
    if args.mode == 'build':
        dest.parent.mkdir(exist_ok=True, parents=True)
    quality = float(subprocess.check_output([args.program, source, dest, args.mode]))
    a, b = source.read_bytes(), dest.read_bytes()
    return (name, len(a), len(b), quality, hashlib.sha256(a).hexdigest(), hashlib.sha256(b).hexdigest())


names = [f'{season}eqc-{x}-{y}.webp' for season in ('', 'spring/', 'summer/', 'winter/')
         for x in range(-2, 12) for y in range(-2, 12)]
print('path', 'bytes16', 'bytes8', 'psnr', 'sha16', 'sha8', sep='\t')
with ThreadPoolExecutor(max_workers=args.jobs) as pool:
    results = []
    for row in pool.map(tile, names):
        print(*row, sep='\t', flush=True)
        results.append(row)
assert min(row[3] for row in results) >= 28
assert sum(row[2] for row in results) <= .45 * sum(row[1] for row in results)

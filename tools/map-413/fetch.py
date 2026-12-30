"""Collect only the GLO-90 sheets covering 104–110 E, 31–35 N."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib, json, subprocess

root = Path('build/m413/raw')
manifest = Path('docs/verification/map-413/tiles.json')
root.mkdir(parents=True, exist_ok=True)
locks = json.loads(manifest.read_text()) if manifest.exists() else {}
def fetch(pair):
    y,x = pair
    name = f'Copernicus_DSM_COG_30_N{y}_00_E{x}_00_DEM'
    file = root/(name+'.tif')
    if not file.exists():
        url = f'https://copernicus-dem-90m.s3.amazonaws.com/{name}/{name}.tif'
        tmp = file.with_suffix('.part')
        subprocess.run(['curl','-fsSL','--retry','4','--max-time','150','-o',str(tmp),url],check=True)
        tmp.replace(file)
    sha = hashlib.sha256(file.read_bytes()).hexdigest()
    if locks:
        assert locks[name]==sha, name
    return name,sha
with ThreadPoolExecutor(5) as pool:
    sums = dict(pool.map(fetch,[(y,x) for y in range(31,35) for x in range(104,110)]))
if not locks:
    manifest.write_text(json.dumps(sums,indent=2)+'\n')
assert len(sums)==24
print('GLO-90',len(sums))

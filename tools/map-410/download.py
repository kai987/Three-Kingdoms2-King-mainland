"""Collect the public GLO-30 tiles in the local build cache only."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib, json, subprocess

cache = Path('build/m410/raw')
manifest = Path('docs/verification/map-410/tiles.json')
base = 'https://copernicus-dem-30m.s3.amazonaws.com/'
cache.mkdir(parents=True, exist_ok=True)
locked = json.loads(manifest.read_text()) if manifest.exists() else {}

def get(key):
    name = f'Copernicus_DSM_COG_10_N{key[0]:02}_00_E{key[1]:03}_00_DEM'
    url = base + name + '/' + name + '.tif'
    file = cache / (name+'.tif')
    if not file.exists():
        tmp = file.with_suffix('.part')
        for attempt in range(24):
            result = subprocess.run(['curl','--fail','--silent','--show-error','--location',
                                     '--connect-timeout','20','--max-time','75','--speed-time','15',
                                     '--speed-limit','350000','-C','-','-o',str(tmp),url])
            if not result.returncode:
                break
            if result.returncode not in (18,28,35,56):
                result.check_returncode()
        result.check_returncode()
        if tmp.stat().st_size < 1000 or tmp.open('rb').read(4) not in (b'II*\x00',b'MM\x00*'):
            raise ValueError('Not a TIFF: '+url)
        tmp.replace(file)
    digest = hashlib.sha256(file.read_bytes()).hexdigest()
    if locked and locked[name] != digest:
        raise ValueError('Digest changed: '+name)
    print(name, file.stat().st_size, digest, flush=True)
    return name,digest

if __name__=='__main__':
    url = base + 'tileList.txt'
    catalog = subprocess.check_output(['curl','-fsSL','--retry','3',url]).decode().splitlines()
    region = {(y,x): f'Copernicus_DSM_COG_10_N{y}_00_E{x}_00_DEM' for y in range(35,40) for x in range(114,120)}
    found = set(catalog).intersection(region.values())
    assert sorted(found)==(manifest.parent/'coverage.txt').read_text().splitlines()
    assert [k for k,v in region.items() if v not in found]==[(38,119)]
    with ThreadPoolExecutor(max_workers=10) as pool:
        hashes=dict(pool.map(get,[k for k,v in region.items() if v in found]))
    assert len(hashes)==29
    if not locked:
        manifest.write_text(json.dumps(hashes,indent=2)+'\n')
    else:
        assert hashes==locked

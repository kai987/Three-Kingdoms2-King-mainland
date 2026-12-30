"""Read public survey inputs into a separate cache, never the live 4.26 tiles."""
import math
import hashlib
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
base=Path('build/m507')
cache=base/'survey'
cache.mkdir(parents=True,exist_ok=True)
def xy(lon,lat):
    return int((lon+180)*64/360),int(32*(1-math.asinh(math.tan(math.radians(lat)))/math.pi))
west,north=xy(60,60)
east,south=xy(144,-10)
def get(item):
    key,url=item
    file=cache/key
    if not file.exists():
        part=file.with_suffix('.part')
        subprocess.run(['curl','--retry','3','--max-time','50','-fsSL',url,'-o',part],check=True)
        part.replace(file)
    return hashlib.sha256(file.read_bytes()).hexdigest()+'  '+str(file)+'\n'
if __name__=='__main__':
    jobs=[(key+'.zip','https://naturalearth.s3.amazonaws.com/50m_physical/ne_50m_'+key+'.zip') for key in ('lakes','rivers_lake_centerlines','land')]
    jobs.extend((f'{i}-{j}.png',f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/6/{i}/{j}.png') for i in range(west,east+1) for j in range(north,south+1))
    with ThreadPoolExecutor(7) as pool:
        rows=list(pool.map(get,jobs))
    (base/'terrain.sha256').write_text(''.join(rows))
    print(len(rows),'survey files')

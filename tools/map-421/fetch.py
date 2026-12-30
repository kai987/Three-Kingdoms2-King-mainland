"""Cache immutable checksummed AWS Terrain Tiles for the survey."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib,math,subprocess
root=Path('build/m421/dem')
root.mkdir(parents=True,exist_ok=True)
def tile(lat):
 return int(128*(1-math.asinh(math.tan(math.radians(lat)))/math.pi))
def get(k):
 x,y=k
 out=root/f'{x}-{y}.png'
 if not out.exists():
  tmp=out.with_suffix('.tmp')
  subprocess.run(['curl','-sfL','--retry','3','--max-time','35',f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/8/{x}/{y}.png','-o',tmp],check=True)
  tmp.replace(out)
 return hashlib.sha256(out.read_bytes()).hexdigest()+'  '+str(out)+'\n'
if __name__=='__main__':
 with ThreadPoolExecutor(8) as pool:
  content=''.join(pool.map(get,[(x,y) for x in range(187,222) for y in range(tile(50),tile(10)+1)]))
 Path('build/m421/tiles.sha256').write_text(content)

"""Extend the frozen 4.21 z8 cache to the complete game projection."""
from fetch import tile,get
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import time
def load(t):
    for n in range(3):
        try:return get(t)
        except Exception:
            if n==2:raise
            time.sleep(2)
if __name__=='__main__':
    tasks=[(x,y)for x in range(179,231)for y in range(tile(50),tile(-10)+1)]
    with ThreadPoolExecutor(10) as threads:
        rows=list(threads.map(load,tasks))
    Path('build/m426/dem.sha256').write_text(''.join(rows))
    print(len(rows),'z8 terrain tiles')

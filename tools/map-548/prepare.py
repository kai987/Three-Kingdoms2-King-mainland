"""Assemble the whole-world survey, including the native DEM behind the margins."""
import numpy as np
from pathlib import Path
from rivers import z,size,core
for name in ['height','relief','slope','form','shade','marsh','islet']:
    dtype='u1' if name in ('form','shade','marsh','islet') else '<u2'
    filename=name+'.raw'
    margin=np.memmap(Path('build/m510')/filename,dtype,'r',shape=size)
    centre=np.memmap(Path('build/m50w' if name in ('marsh','islet') else 'build/m426')/filename,dtype,'r',shape=(14400,14976))
    with (z/filename).open('wb') as f:
        margin[:2400].tofile(f)
        for y in range(0,14400,200):
            np.column_stack([margin[y+2400:y+2600,:2496],centre[y:y+200]]).tofile(f)
    print(name,flush=True)

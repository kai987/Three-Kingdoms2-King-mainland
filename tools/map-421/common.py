import json, gzip
from pathlib import Path
import numpy as np

B=Path('build/m421')
D=B/'public'
S=8
W,H=1248*S,1200*S
origin=np.array([312,0])
def read(path):
    return json.loads(Path(path).read_bytes())
def save(path,obj):
    Path(path).write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n')
def xy(a):
    return np.round(np.asarray(a)/[26,-30]+[72,50],6).tolist()
def ij(a):
    return ((np.asarray(a)-origin)*S).astype(int)[...,::-1]
def pt(rc):
    return ((np.asarray(rc)[...,::-1]+.5)/S+origin).tolist()
def pack(file,arrays):
    with file.open('wb') as f, gzip.GzipFile(filename='',fileobj=f,mode='wb',mtime=0,compresslevel=5) as z:
        for a in arrays:
            z.write(a.tobytes())
def grid():
    for i in range(1,5):
        for j in range(4):
            sub=i in (2,3) and j in (1,2)
            for n in range(4 if sub else 1):
                yield chr(65+i)+str(j+1)+(f'-{n+1}' if sub else ''),[312*i+156*(n%2),300*j+150*(n//2),156 if sub else 312,150 if sub else 300]
def region(p):
    return next(k for k,(x,y,w,h) in grid() if x<=p[0]<x+w and y<=p[1]<y+h)
a=read('build/m420/public/atlas.json')
reg=read(B/'register.json')

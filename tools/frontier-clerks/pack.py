"""Read atlas border positions. Delegate WebP extraction/encoding to libwebp."""
import json
from pathlib import Path
import subprocess, sys
import numpy as np
import cv2

out = Path('docs/verification/frontier-clerks')
build = Path('build/clerks')
tiles = build/'tiles'
tiles.mkdir(exist_ok=True)
sheets = json.loads((out/'sheets.json').read_text())

def cuts(image, count, delta=.045):
    span = image.shape[1] / count
    edge = np.abs(np.diff(image.astype(np.float32), axis=1)).mean(axis=(0,2))
    breaks = [0]
    for i in range(1,count):
        a,b = round(span*(i-delta)),round(span*(i+delta))
        breaks.append(int(edge[a:b].argmax())+a+1)
    return breaks + [image.shape[1]]

for path in sorted((build/'raw').glob('*.png')):
    key = path.stem
    if key not in sheets or (len(sys.argv)>1 and key not in sys.argv):continue
    spec = sheets[key]
    if isinstance(spec,list):
        rows,cols = (4,6) if len(spec)==2 else (5,7)
    else:
        rows,cols = spec['size']
    src = cv2.imread(str(path))
    X,Y = cuts(src,cols),cuts(src.transpose((1,0,2)),rows,.16)
    if isinstance(spec,dict):
        X,Y = spec.get('x',X),spec.get('y',Y)
    print(key,X,Y,flush=True)
    for y in range(rows):
        for x in range(cols):
            file=tiles/f'{key}-{y+1}{x+1}.webp'
            if file.exists() and len(sys.argv)==1:continue
            size=(min(X[x+1]-X[x],Y[y+1]-Y[y])-10)//2*2
            left,top=(X[x]+X[x+1]-size)//4*2,(Y[y]+Y[y+1]-size)//4*2
            subprocess.run(['cwebp','-quiet','-crop',str(left),str(top),str(size),str(size),'-resize','224','224','-q','94','-m','6','-exact',str(path),'-o',str(file)],check=True)

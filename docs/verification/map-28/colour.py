"""Fixed-window colour check. Read unchanged browser captures including labels."""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

folder = Path(__file__).resolve().parent
baseline = folder.parent/'map-27'/'summer.png'
candidate = Path(sys.argv[1]) if len(sys.argv)>1 else folder/'summer.png'
windows = {'chengdu':(169,340,275,454), 'plains':(420,115,865,320)}

def measure(name):
    data = np.asarray(Image.open(name))[:,:,:3].astype(float)
    assert data.shape==(800,1280,3)
    result = {}
    for key,(x,y,u,v) in windows.items():
        rgb = data[y:v,x:u]
        value = rgb.max(axis=2)
        result[key] = round(100*float(((value-rgb.min(axis=2))/np.maximum(1,value)).mean()),2)
    return result

before,after = measure(baseline),measure(candidate)
print(json.dumps(dict(windows=windows,before=before,after=after),indent=2))
assert all(after[k]>before[k] for k in windows)

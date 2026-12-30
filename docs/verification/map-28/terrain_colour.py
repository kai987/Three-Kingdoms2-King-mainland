"""Read-only colour measurements on the two base maps without overlays."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output
from io import BytesIO
import numpy as np
from PIL import Image

base = '0beb3851ab7c9b54d2d620a431e588b1c661b180'
asset = 'game/assets/map-regions.webp'
windows = {'chengdu': (180,450,290,570), 'plains': (445,211,915,428)}

def stats(raw):
    with Image.open(BytesIO(raw)) as image:
        assert image.size==(5408,4096)
        values = {'sha256':sha256(raw).hexdigest()}
        for key,(x,y,u,v) in windows.items():
            rgb = np.asarray(image)[4*y:4*v,4*x:4*u,:3].astype(float)
            hi = rgb.max(axis=2)
            values[key] = round(100*float(((hi-rgb.min(axis=2))/np.maximum(hi,1)).mean()),2)
        return values

print(json.dumps(dict(windows=windows,before=stats(check_output(['git','show',base+':'+asset])),
                      after=stats(Path(asset).read_bytes())),indent=2))

"""Build preview-only geometry. The shipped survey and coastline stay read-only."""
from pathlib import Path
from hashlib import sha256
import json, runpy

out=Path('build/han-autonomy')
module=runpy.run_path('tools/map-558/curves.py')
cv2=module['cv2']
np=module['np']
curve=module['curve']
mask=cv2.dilate(module['coast_mask'](),cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9)))
variants={v:{} for v in (0,50,75,100)}
fit=module['fit']
samples=module['samples']
for index,raw in enumerate(module['register']()['arcs'],1):
    points=np.array(raw).reshape(-1,2)/32
    def capture(soft):
        original=samples(points,.125)
        for v in (50,75):
            variants[v][index]=fit(original+(soft-original)*v/100)
        return fit(soft)
    curve.__globals__['fit']=capture
    controls=curve(points,mask)
    if controls:
        variants[100][index]=controls
release=Path('game/map-border-curves.js').read_text()
assert json.dumps(variants[100],separators=(',',':'))==release.split('=',1)[1].strip(';\n')
for v,m in variants.items():
    js='globalThis.GameBorderCurves='+json.dumps(m,separators=(',',':'))+';\n'
    (out/f'curves-{v}.js').write_text(js)
    print(v,len(m),sha256(js.encode()).hexdigest())

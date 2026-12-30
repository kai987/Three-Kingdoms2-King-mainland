"""Build preview-only geometry. The shipped survey and coastline stay read-only."""
from pathlib import Path
from hashlib import sha256
import json, runpy

out=Path('build/han-autonomy')
module=runpy.run_path('tools/map-558/curves.py')
cv2=module['cv2']
np=module['np']
mask=cv2.dilate(module['coast_mask'](),cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9)))
variants={v:{} for v in (0,50,75,100)}
for index,raw in enumerate(module['register']()['arcs'],1):
    points=np.array(raw).reshape(-1,2)/32
    pair=module['samples_for_curve'](points,mask)
    if pair is not None:
        for v in (50,75,100):
            variants[v][index]=module['controls_at'](*pair,v)
release=Path('game/map-border-curves.js').read_text()
assert json.dumps(variants[module['percent']],separators=(',',':'))==release.split('=',1)[1].strip(';\n')
# The game replaces inland controls with the dated shore edition. Resolve
# the same offsets as registerShores after both optional regional packs.
def dataset(key):
    return json.loads(Path('game/map-'+key+'.js').read_text().split('=',1)[1].strip(';\n'))
shore=dataset('shores')
offset=1+sum(len(dataset(k)['arcs']) for k in ('india','silk-road'))
for key,expected in shore.get('curves',{}).items():
    points=np.array(shore['arcs'][key]).reshape(-1,2)/32
    pair=module['samples_for_curve'](points,mask)
    index=int(key)+(offset if int(key)>shore['base'] else 0)
    for level in (50,75,100):
        variants[level][index]=module['controls_at'](*pair,level)
    assert variants[module['percent']][index]==expected
for v,m in variants.items():
    js='globalThis.GameBorderCurves='+json.dumps(m,separators=(',',':'))+';\n'
    (out/f'curves-{v}.js').write_text(js)
    print(v,len(m),sha256(js.encode()).hexdigest())

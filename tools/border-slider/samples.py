"""Take aligned survey / constrained smooth samples before the Map 5.58 fitter."""
import json
from pathlib import Path
import sys
sys.path.insert(0, 'tools/map-558')
import curves as source
import numpy as np

work = Path('build/border-slider')
out = work/'site'
arcs = json.loads((work/'arcs.json').read_text())
mask = source.cv2.dilate(source.coast_mask(),
                         source.cv2.getStructuringElement(source.cv2.MORPH_ELLIPSE,(9,9)))
# The slider keeps its original 100% endpoint independently of the game setting.
lookup = {}
offset = 0
with (out/'samples.bin').open('wb') as file:
    for key,(line,controls) in arcs.items():
        raw = np.array(line).reshape(-1,2)/32
        p, soft = source.samples_for_curve(raw,mask)
        assert source.controls_at(p,soft,source.percent)==controls, key
        assert np.array_equal(p[[0,-1]], soft[[0,-1]]), key
        table = np.column_stack((p,soft-p)).astype('<f8')
        table.tofile(file)
        lookup[key]=[line,source.fit(soft),offset,len(p)]
        offset+=table.size
(out/'arcs.json').write_text(json.dumps(lookup,separators=(',',':'))+'\n')
print(len(lookup),'matched curves,',offset//4,'paired samples')

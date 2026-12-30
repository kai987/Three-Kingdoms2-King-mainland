"""Independent before and after checks on fitted centres and navigation endpoints."""
import json
from hashlib import sha256
from pathlib import Path
import numpy as np
from survey import collect, measure, parallel, WIDTHS
from river_curves import read_chart, world, CANALS, DENSE
from geographic_routes import resample

b = Path('build/m38')
art = json.loads((b/'extent.json').read_bytes())
lanes = art.pop('riverLanes')
lines = art['geography'].pop('riverArt')['lines']
digest = sha256(json.dumps(art, separators=(',',':')).encode()).hexdigest()
assert digest=='345728087da05e5e851e9c000683fdb059c3459fe03e1c4ed13a3a9c941e1f12'
assert lanes == read_chart('map-river-curves.js')
raw = read_chart('map-geography.js')['paths']
base, outside = collect()
source = {k:p for k,p in base}
fitted = {r['key']:np.asarray(r['points'])[:,:2] for r in lines}
matched = []
# Count original navigation strokes only once when checking the set of
# waterways. Dense surveys can coincide with simplified game routes.
updated = [(k, fitted.get(k,line) if k!='du:head' else line) for k,line in base]
# The two Jinsha sections are separate references.
updated = [(k, old if k=='Jinsha' else p) for (k,p),(_,old) in zip(updated,base)]
contacts = parallel(updated+outside)
(b/'parallel.json').write_text(json.dumps(contacts,ensure_ascii=False,separators=(',',':'))+'\n')
for row in contacts:
    if set(row['pair']) <= {'zhang','ziya','daqing'}:
        assert row['gap'] < .5, row

for k, p in fitted.items():
    if k in CANALS:
        np.testing.assert_allclose(p, source[k], atol=1e-9)
    if not p[0].size or k[0].isdigit() or k in CANALS | DENSE or k=='du:head' or np.array_equal(p,source[k]):
        continue
    a, before = measure(source[k])
    n, after = measure(p)
    matched.append(dict(key=k, naturalWidthClass=k in WIDTHS, before=[a, before], after=[n,after]))
before, after = [np.sum([r[k] for r in matched],axis=0).tolist() for k in ['before','after']]
print('Straight windows', before, 'to', after)
# Compare just the sparse Yangtze and Huai tributaries independently.
tributaries = set('min_head qingyi_shu tuo chishui wu jialing_head bailong fu_head qu ba_qu dan du tangbai tang qingjiang lishui zi you yuan_head xiang_head xiao lei gan_head gong xiu fu_jiangxi xin rao yuxi qingyi ying ru pi shi fei wo_upper si yi_shu sui shu_old bian'.split())
tributaries.update(k for k in WIDTHS if k.startswith(('xiang:', 'gan:', 'fu:', 'jialing:', 'min:', 'yuan:', 'wo:')))
selected = [r for r in matched if r['key'] in tributaries]
subset = [np.sum([r[k] for r in selected],axis=0).tolist() for k in ['before','after']]
print('Yangtze and Huai',len(selected),subset)
assert 2*subset[1][1] <= subset[0][1]
for r in matched:
    if r['after'][1]>2:
        print(r)
for tag, p in lanes.items():
    assert np.array_equal(np.asarray(raw[tag])[[0,-1]],np.array(p)[[0,-1]]), tag
checks = {}
for key in ['ziya','daqing','zhang']:
    a = fitted[key]
    checks[key] = a[np.linalg.norm(a-[1160.63,342.75],axis=1).argmin():]
    np.testing.assert_array_equal(checks['ziya'], checks[key])
print('Shared trunk',len(checks['ziya']), 'samples')
markers = ['879 168:956 135','941 165:956 135','933 141:956 135']
for key in markers:
    assert key in lanes or ':'.join(key.split(':')[::-1]) in lanes
all_legs = []
for k,v in lanes.items():
    all_legs.append([k, world(resample(v, .18)).tolist()])
(b/'navigation.json').write_text(json.dumps(all_legs, separators=(',',':')))
report=dict(originalGrid=digest, lanes=len(lanes), sharedSamples=len(checks['ziya']),
            before=before, after=after, tributaries=subset, matches=matched)
(b/'curves.json').write_text(json.dumps(report,separators=(',',':'))+'\n')
assert 2*after[1] <= before[1]

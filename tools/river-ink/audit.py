"""Reconcile the drawing spans with the accepted river samples and dated owners."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from shapely import LineString

sys.path.insert(0, 'tools/shore')
from terrain import read, OUT

dest = Path('docs/verification/river-ink')
atlas, data, edition = map(read, ('survey', 'gis-data', 'shores'))
ink = edition.pop('riverStrokes')
assert edition.pop('service') == json.loads((OUT/'passage.json').read_text())
assert edition == json.loads((OUT/'interfaces.json').read_text())
lines = {}
for key, (mode, coords, *_) in data['paths'].items():
    gate = atlas['mouths'].get(key)
    if not gate and mode != 'river':
        continue
    if gate and len(gate) > 1:
        rev, j, x, y = gate
        coords = [[x,y]] + coords[j:] if rev else coords[:j] + [[x,y]]
    lines[key] = LineString(coords)

rows = ['arc\tfirst_vertex\tlast_vertex\tlength\tchannels']
pairs = set()
for arc, flat in sorted(edition['arcs'].items(), key=lambda row: int(row[0])):
    points = np.asarray(flat).reshape(-1, 2)/32
    spans = ink.get(arc, [])
    if not spans:
        rows.append(f'{arc}\t0\t{len(points)-1}\t{LineString(points).length:.6f}\tsolid')
    last = 0
    for i, j, keys in spans:
        assert last <= i < j < len(points) and keys
        last = j
        run = LineString(points[i:j+1])
        for key in keys:
            assert lines[key].buffer(1/32).covers(run), (arc, key)
            pairs.add((arc,key))
        rows.append(f"{arc}\t{i}\t{j}\t{run.length:.6f}\t{'|'.join(keys)}")
(dest/'spans.tsv').write_text('\n'.join(rows)+'\n')
accepted = [(r['arc'],r['channel']) for r in csv.DictReader(
    (OUT/'rivers.tsv').read_text().splitlines(), delimiter='\t') if r['result']=='matched']
assert len(accepted) == 186 and not set(accepted)-pairs
print(len(ink), 'arcs,', sum(map(len,ink.values())), 'spans,', len({k for _,k in pairs}),
      'channels,', len(edition['arcs'])-len(ink), 'entirely solid')

owners = json.loads(Path('build/shore/owners.js').read_text().split('=',1)[1].strip(';\n'))
rows = ['epoch\teligible_arcs\tshared_border_arcs\tdotted_spans\tshared_service_spans']
assert owners.keys() == atlas['dates'].keys()
for epoch, sites in sorted(atlas['dates'].items()):
    sides = {}
    for city, index in sites.items():
        rings = edition['shapes'].get(str(index),atlas['shapes'][index])[0]
        for ring in rings:
            for ref in ring:
                arc = str(abs(ref))
                if arc in ink:
                    sides.setdefault(arc,[]).append(owners[epoch][city])
    borders = [k for k,v in sides.items() if v[0] != (v[1] if len(v)>1 else 'neutral')]
    runs = [r for k in borders for r in ink[k]]
    rows.append(f'{epoch}\t{len(sides)}\t{len(borders)}\t{len(runs)}\t{sum(len(r[2])>1 for r in runs)}')
(dest/'openings.tsv').write_text('\n'.join(rows)+'\n')
print(len(owners), 'paired openings')

if len(sys.argv)>1:
    web = Path(sys.argv[1])
    manifest = json.loads((web/'runtime/build.json').read_text())
    records = []
    for name in ('map-shores.js','map-survey-view.js','map-realms.js','map-gis.js','style.css','court.css'):
        raw = Path('game',name).read_bytes()
        if name.endswith('.css'):
            raw = raw.replace(b"url('/assets/", b"url('assets/").replace(b'url("/assets/',b'url("assets/')
        digest = sha256(raw).hexdigest()
        assert (web/name).read_bytes()==raw and manifest['files'][name]['sha256']==digest, name
        records.append(f'{digest}  {name}')
    (dest/'bundle.sha256').write_text('\n'.join(records)+'\n')
    print(len(records),'paired web files')

"""Verify the published overlay independently from the derivation."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
from shapely import LineString, Point
from shapely.ops import substring
from contacts import matches, registered
REPORT = Path("docs/verification/estuary")
RESULT = REPORT.parent/"river64"
from ink import river_strokes
from terrain import read, OUT


def bundle(target):
    output = Path(target)
    manifest = json.loads((output/'runtime/build.json').read_text())
    html = (output/'index.html').read_text()
    records = []
    for name in ('map-survey.js','map-gis-data.js','map-survey-view.js','map-shores.js',
                 'map-realms.js','map-people.js','map-gis.js','app.js','style.css',
                 'map-commerce.js','map-topics.js','strategy.js','order-confirm.js','command-books.js'):
        raw = Path('game',name).read_bytes()
        if name.endswith('.css'):
            raw = raw.replace(b"url('/assets/", b"url('assets/").replace(b'url("/assets/',b'url("assets/')
        digest = sha256(raw).hexdigest()
        assert (output/name).read_bytes()==raw and manifest['files'][name]['sha256']==digest, name
        records.append(f'{digest}  {name}')
    assert html.index('map-shores.js')<html.index('map-survey-view.js')<html.index('map-gis.js')
    panels = {}
    for edition in (REPORT,RESULT):
        for item in (edition/'assets.tsv').read_text().splitlines()[1:]:
            season,panel,old,digest,*_=item.split('\t')
            if (season,panel) in panels:
                assert panels[season,panel]==old
            panels[season,panel]=digest
    for (season,panel),digest in panels.items():
        name='assets/map-426/'+('' if season=='autumn' else season+'/')+panel+'.webp'
        assert sha256((output/name).read_bytes()).hexdigest()==digest, name
        records.append(f'{digest}  {name}')
    with ZipFile(output/'runtime/python.zip') as archive:
        for name in ('mahan','session','world_campaign','cattle_routes','market_borders',
                     'supply_contracts','merchandise','industry','campaign'):
            src = 'source/remake/'+name+'.py'
            assert archive.read(src)==Path(src).read_bytes()
            records.append(f'{sha256(archive.read(src)).hexdigest()}  {src}')
    (RESULT/'bundle.sha256').write_text('\n'.join(records)+'\n')
    print('bundle',len(manifest['files']),'assets,',len(records),'paired')


def audit():
    atlas, data, edition = map(read,('survey','gis-data','shores'))
    service = edition.pop('service')
    assert edition.pop('riverStrokes')==river_strokes(edition)
    assert edition==registered()
    assert service==json.loads((OUT/'passage.json').read_text())
    assert edition['base']==len(atlas['arcs'])
    shapes = edition['shapes']
    arcs = {int(i):LineString(np.array(nums).reshape(-1,2)/32) for i,nums in edition['arcs'].items()}
    summary = ['arc\tchannel\tmax_offset']
    for row in matches():
        key = row['channel']
        points = data['paths'][key][1]
        cut = atlas['mouths'].get(key)
        if cut and len(cut)>1:
            end,j,*gate = cut
            points = [gate]+points[j:] if end else points[:j]+[gate]
        reach = substring(LineString(points),float(row['first']),float(row['last']))
        edge = arcs[int(row['arc'])]
        drift = max(edge.distance(Point(pt)) for pt in reach.coords)
        assert drift<=1/32, (key,drift)
        summary.append(f"{row['arc']}\t{key}\t{drift:.6f}")
    (RESULT/'bank-offsets.tsv').write_text('\n'.join(summary)+'\n')
    pockets = [set(map(int,v.split(','))) for v in Path('docs/verification/map-559/pockets.tsv').read_text().splitlines()[1:]]
    assert len(pockets)==11
    for date,sites in atlas['dates'].items():
        used = {}
        for site,idx in sites.items():
            rings,area,_ = shapes.get(str(idx),atlas['shapes'][idx])
            assert area>0
            for ring in rings:
                for ref in ring:
                    used.setdefault(abs(ref),[]).append((site,ref))
        outer = {i for i,side in used.items() if len(side)==1}
        assert not any(p<=outer for p in pockets),date
        assert {k for k,r in used[72]}=={'guonei','liaodong'}
        assert {k for k,r in used[400]}=={'guangling','wujun'}
        assert any({k for k,r in side}=={'gaya','mokji'} for side in used.values())
    print(len(summary)-1,'registered river matches,', len(pockets),'former gaps,',len(atlas['dates']),'epochs')


audit()
if len(sys.argv)>1:
    bundle(sys.argv[1])

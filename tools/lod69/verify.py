"""Recompute the camera pairs, actual asset footprint and optional built-site integrity."""
import csv
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

folder = Path('docs/verification/lod69')
assets = Path('game/assets/map-426')


def read(name):
    return json.loads((folder / (name + '.json')).read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(paths):
    return sorted(p[p.index('winter/'):] for p in paths)


plan = read('plan')
targets = plan['targets']
manifest = list(csv.DictReader((folder / 'levels.tsv').open(), delimiter='\t'))
seasons = ('', 'winter/', 'spring/', 'summer/')
grids = {f'{s}eqc-{i}-{j}.webp' for s in seasons for i in range(-2,12) for j in range(-2,12)}
plates = {s + name + '.webp' for s in seasons for name in ('expanded','world')}
expected = {d + '/' + k for d in ('d4','d6','d12') for k in grids}
expected |= {d + '/' + k for d in ('atlas1','atlas2','atlas4') for k in plates}
assert {r['path'] for r in manifest} == expected and len(manifest) == len(expected)
added = sum(int(r['bytes']) for r in manifest)
psnr = min(float(r['psnr']) for r in manifest)
assert added <= targets['maxNewBytes'] and psnr >= targets['minRGBPSNR']
sources = {name: digest(assets/name) for name in grids|plates}
for row in manifest:
    name = row['path']
    directory, original = name.split('/',1)
    if original in grids:
        scale = int(directory[1:])
        dim = (156*scale+2, 150*scale+2)
    else:
        scale = int(directory[-1])/2
        dim = (2184*scale,2100*scale) if original.endswith('expanded.webp') else (1872*scale,1800*scale)
    assert (int(row['width']),int(row['height'])) == dim
    assert row['source'] == sources[original] and digest(assets/name) == row['sha256'], name
    assert int(row['bytes']) == (assets/name).stat().st_size
print('New WebP count, bytes, min PSNR',len(expected),added,psnr)
if len(sys.argv) > 1 and not sys.argv[1].startswith('--'):
    site = Path(sys.argv[1])
    build = json.loads((site/'runtime/build.json').read_text())
    for name in expected | grids | plates | {'mid/'+k for k in grids}:
        path = assets/name
        key = str(path.relative_to('game'))
        assert digest(site/key) == build['files'][key]['sha256'] == digest(path), key
    print('Web build verified',len(expected)+2*len(grids)+len(plates))


def verify_row(row):
    assert math.isclose(row['camera']['zoom'],row['z'])
    assert row['overview'].endswith('winter/expanded.webp')
    files = row['paths'] or [row['overview']]
    assert 'winter/' in files[0]
    assert bool(row['paths']) == bool(row['drawn'])
    level = row['level']
    if row['paths']:
        assert level in targets['tiles']
        prefix = {4:'d4/',6:'d6/',8:'mid/',12:'d12/',16:''}[level]
        assert all(f.startswith(prefix+'winter/eqc-') for f in files)
        pixels = (156*level+2)*(150*level+2)
    else:
        assert level in targets['overviews']
        prefix = '' if level == 3 else f'atlas{int(level*2)}/'
        assert files == [prefix+'winter/expanded.webp']
        pixels = 2184*2100*level*level
    assert row['decoded'] == pixels*len(files)
    assert row['bytes'] == sum((assets/f).stat().st_size for f in files)


def compare(names, count):
    names.insert(-1,'trials/B2/'+names[-1])
    docs = [read(n) for n in names]
    assert all(not d['errors'] and len(d['rows']) == count for d in docs)
    assert len({d['browser'] for d in docs}) == 1
    pairs = list(zip(*(d['rows'] for d in docs)))
    for original, intermediate, trial, corrected, final in pairs:
        for row in (original, intermediate, trial, corrected, final):
            verify_row(row)
            for k in ('width','height','dpr','fullscreen','z','camera','cities','viewport','view','display'):
                assert row[k] == final[k], (names,k)
            if row['paths'] and final['paths']:
                assert canonical(row['paths']) == canonical(final['paths'])
        for left,right in [(intermediate,trial),(original,corrected),(corrected,final),(original,final)]:
            if left['drawn'] and right['drawn']:
                assert left['drawn'] <= right['drawn']
        if final['level'] not in (3,16):
            assert (final['drawn'] or final['display']) <= final['level']*targets['maxMagnification']+.002
        if final['z']==32 and final['width'] in (402,440):
            if final['fullscreen']:
                assert final['drawn']>=16 and final['level']==16
            else:
                assert abs(final['drawn']/final['display']-1)<.01
        if final['width']==2560 and final['z']==32:
            assert final['level']==16
        if (final['width'],final['dpr'],final['z']) in [(2560,1.5,24),(390,2,32)]:
            assert final['decoded'] < original['decoded']
    return pairs


pairs = compare(['control','result','trials/candidate','candidate'],57)
assert [r[0]['z'] for r in pairs] == plan['scenes']['zoom']*3
pairs += compare(['phones-before','phones-after','trials/phones-final','phones-final'],30)
pairs += compare(['iphone-before','iphone-after','trials/iphone-final','iphone-final'],54)
assert {p[-1]['level'] for p in pairs} == set(targets['tiles']+targets['overviews'])
for scope, rows in [('all',pairs),('close',[p for p in pairs if p[0]['z']>=12]),
                    ('paired tiles',[p for p in pairs if p[0]['z']>=12 and p[0]['paths'] and p[-1]['paths']])]:
    for key in ['decoded','bytes']:
        totals = [sum(row[key] for row in arm) for arm in zip(*rows)]
        print(scope,len(rows),key,totals,round((1-totals[-1]/totals[0])*100,2))
        assert totals[-1]<totals[0]
# Count a file only once per simulated page. This is a cold-cache lower
# bound for the surveyed stops, not an HTTP trace or a memory high-water mark.
unique_bytes = []
for arm in zip(*pairs):
    files = {(r['width'],r['height'],r['dpr'],r['fullscreen'],file)
             for r in arm for file in [r['overview'],*r['paths']]}
    unique_bytes.append(sum((assets/p[-1]).stat().st_size for p in files))
    print('Distinct assets per viewport',len(files),unique_bytes[-1])
assert unique_bytes[-1] < min(unique_bytes[:4])
if '--samples-only' not in sys.argv:
    scenes = read('scenes')
    assert not scenes['errors'] and len(scenes['results'])==4
    assert len(read('panel')['rows'])==30
    for row in read('restore'):
        assert not row['errors'] and not row['repeat']['writes']
        assert not row['restore']['jobs'] and row['restore']['same'] and row['pan']['writes']==1
    subprocess.run(['node','tools/gl61/map.cjs',str(folder/'map.json'),'verify','--phones'],check=True)

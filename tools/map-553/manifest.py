"""Record climate and drawing inputs; verify runtime delivery independently."""
import csv
import hashlib
import json
from pathlib import Path

archive = Path('docs/verification/map-553')
maps = Path('game/assets/map-426')
inputs = [Path('docs/verification/map-551/climate.tsv'), Path('tools/map-547/rules.json'),
          Path('build/m548/atlas.h'), Path('tools/map-548/biomes.h'),
          Path('tools/map-512/footprint.h'), Path('tools/map-512/banks.h')]
for name in ('tavg','prec','tmin'):
    inputs.append(Path('build/m553/climate')/f'wc2.1_10m_{name}.zip')
for base,names in [
        ('m510','islet marsh ridge light mass texture elevation settlement'),
        ('m512','corridors clearings'),
        ('m548','height relief slope form shade shore arid steppe pine moist seasonal evergreen thorn salt wood shorewood banks'),
        ('m553','tavg0 tavg1 tavg2 prec0 prec1 prec2')]:
    inputs.extend(Path('build')/base/(name+'.raw') for name in names.split())
inputs.extend(Path('build')/('m50w' if k<22 else 'm506')/f'{k}.rgb' for k in range(25))
for name in ('campaigns','supplements'):
    index = Path('game/data')/name/'index.json'
    inputs.append(index)
    inputs.extend(Path('game/data')/key for key in json.loads(index.read_text())['catalogs'])
inputs.extend(maps/name for name in ['expanded.webp','world.webp'])
inputs.extend(maps.glob('eqc-*.webp'))


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def write(target, paths):
    with target.open('w') as f:
        for p in sorted(set(paths)):
            if p.is_file() and p != target:
                print(sha(p),p,sep='  ',file=f)


assert len(set(inputs))==len(inputs) and all(p.is_file() for p in inputs)
write(archive/'inputs.sha256',inputs)
with (archive/'assets.tsv').open() as f:
    rows = list(csv.DictReader(f,delimiter='\t'))
outputs = []
for row in rows:
    path = maps/row['season']/(row['panel']+'.webp')
    assert sha(path)==row['webp_sha256'],path
    outputs.append(path)
assert len(set(outputs))==len(rows)==594
assert Path('source/remake/world_normals.py').read_bytes()==Path('build/m553/normals.py').read_bytes()
outputs.extend(Path('source/remake')/(stem+'.py') for stem in
               'linked_weather regional_hazards road_disasters seismic_belts winter_weather world_climate world_normals'.split())
outputs.extend(Path('game')/name for name in ('app.js','map-landscape.js','serve.py'))
outputs.extend(Path('tests')/name for name in
               ('test_remake_world_climate.py','test_remake_map_detail.cjs','test_remake_web_build.py'))
write(archive/'SHA256SUMS',outputs+list(archive.iterdir())+list(Path('tools/map-553').iterdir()))
print(len(inputs),'inputs;',len(rows),'installed seasonal WebP assets match')

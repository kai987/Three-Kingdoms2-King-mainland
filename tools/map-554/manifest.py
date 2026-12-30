"""Rebuild input and delivery manifests, or compare a web bundle with the reviewed bitmaps."""
from pathlib import Path
import hashlib,csv,sys,json
evidence=Path('docs/verification/map-554')
art=Path('game/assets/map-426')
def digest(file):
    with file.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def table(file):
    with file.open() as stream:return list(csv.DictReader(stream,delimiter='\t'))
def image(row):
    return art / ('' if row['season']=='autumn' else row['season']) / (row['panel'].removesuffix('.webp')+'.webp')
def save(file,items):
    file.write_text(''.join(f'{items[path]}  {path}\n' for path in sorted(items)))
updates={image(row):row for row in table(evidence/'assets.tsv')}
js=[Path('game')/x for x in ['app.js','map-gis.js','map-harbours.js']]
if '--bundle' in sys.argv:
    bundle=Path(sys.argv[sys.argv.index('--bundle')+1])
    files=json.loads((bundle/'runtime/build.json').read_text())['files']
    for src in [*updates,*js]:
        key=src.relative_to('game')
        expected=updates[src]['webp_sha256'] if src in updates else digest(src)
        assert expected==digest(bundle/key)==files[str(key)]['sha256'],str(key)
    print('Packaged art and registration',len(updates),'+',len(js),'files verified, bundle size',len(files))
    sys.exit()
base=Path('docs/verification')
previous=base/'map-553'
frozen={Path(row[66:]):row[:64] for row in (previous/'inputs.sha256').read_text().splitlines() if row[66:].startswith('build/')}
for n in map(int,(evidence/'panels.txt').read_text().split()):
    key=f'eqc-{n%14-2}-{n//14-2}'
    path=Path('build/m548/raw')/(key+'.rgb')
    frozen[path]=digest(path)
for name in ['game/map-gis-data.js','game/map-rim-data.js','game/map-rim-districts.js','game/map-canal-data.js',
             'source/remake/survey_march_data.py','tools/map-554/channels.json','tools/map-548/rivers.py',
             'tools/map-548/audit.py','tools/map-548/index.html','tools/map-548/biomes.h','tools/map-553/draw.cpp',
             'tools/map-553/compile.py','tools/map-553/phenology.h','tools/map-512/footprint.h','tools/map-512/banks.h',
             'build/m545/after/catalog.json','build/m548/as-mouths.tsv','docs/verification/map-553/assets.tsv',
             'docs/verification/map-548/panels.tsv','docs/verification/map-548/water.tif','docs/verification/map-548/world.gpkg',
             'docs/verification/map-548/ecoregions.tif','docs/verification/map-548/ecoregions.tsv']:
    frozen[Path(name)]=digest(Path(name))
for row in table(previous/'assets.tsv')+[dict(row,season='autumn',webp_sha256=row['sha256']) for row in table(base/'map-548/panels.tsv')]:
    path=image(row)
    if path not in updates:frozen[path]=row['webp_sha256']
    else:assert updates[path]['previous_sha256']==row['webp_sha256']
save(evidence/'inputs.sha256',frozen)
paths=[*updates,*js,*evidence.iterdir(),*Path('tools/map-554').iterdir()]
paths.extend(Path(k) for k in ['AGENTS.md','docs/map-development.md','docs/testing.md','gis/map-contract.json','gis/README.md',
                                'tests/test_remake_map_harbours.cjs','tests/test_remake_map_shore.cjs'])
save(evidence/'SHA256SUMS',{p:digest(p) for p in paths if p.is_file() and p.name!='SHA256SUMS'})

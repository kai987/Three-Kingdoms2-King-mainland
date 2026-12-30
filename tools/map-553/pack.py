"""Verify the offline web build, including every nested static URL and the game bundle."""
import csv
import json
import sys
from pathlib import Path
from zipfile import ZipFile

out = Path(sys.argv[1])
manifest = json.loads((out/'runtime/build.json').read_text())
files = manifest['files']
with Path('build/m553/assets.tsv').open() as f:
    rows = list(csv.DictReader(f, delimiter='\t'))
assert len(rows)==594
for r in rows:
    key = 'assets/map-426/{season}/{panel}.webp'.format(**r)
    assert files[key] == {'bytes':int(r['bytes']),'sha256':r['webp_sha256']},key
assert 'data-gis="' in (out/'index.html').read_text()
engine = json.loads((out/'runtime/engine-manifest.json').read_text())
with ZipFile(out/engine['python_bundle']['url']) as code:
    for key in ('remake/world_climate.py','remake/world_normals.py'):
        assert code.read('source/'+key) == (Path('source')/key).read_bytes()
print(len(rows),'seasonal maps, GIS stamp and two local weather modules verified in the Web build')

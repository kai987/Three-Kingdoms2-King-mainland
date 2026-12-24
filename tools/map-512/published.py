"""Match the local web build and the survey overview with the accepted raster."""
import csv
import hashlib
import json
from pathlib import Path

site = Path('build/m426/site')
atlas = Path('build/m503/public/map510')
files = json.loads((site / 'runtime/build.json').read_text())['files']
with Path('build/m512/panels.tsv').open() as records:
    expected = {row['tile'].removesuffix('.webp') + '.webp': row['after']
                for row in csv.DictReader(records, delimiter='\t')}
assert len(expected) == 198
for name, sha in expected.items():
    assert sha == files['assets/map-426/' + name]['sha256'], name
for name in ('map-gis.js', 'map-gis-data.js', 'map-landscape.js'):
    assert hashlib.sha256(Path('game', name).read_bytes()).hexdigest() == files[name]['sha256'], name
assert hashlib.sha256((atlas / 'expanded.webp').read_bytes()).hexdigest() == expected['expanded.webp']
assert (atlas / 'world.gpkg').read_bytes() == Path('build/m512/world.gpkg').read_bytes()
print('Matched 196 raster tiles, two overviews, camera, GIS, ship renderer, atlas image and GeoPackage')

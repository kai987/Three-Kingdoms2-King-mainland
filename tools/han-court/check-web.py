"""Inspect the emitted runtime, including the packed scenario previews and all four paintings."""
import gzip
import json
from pathlib import Path
from zipfile import ZipFile

from baseline import digest
from remake.preview_transport import unpack

site = Path('build/han-court/web')
engine = site / 'runtime'
with ZipFile(engine / 'python.zip') as bundle:
    src = 'source/remake/han_court.py'
    assert bundle.read(src) == Path(src).read_bytes()
previews = unpack(json.loads(gzip.decompress((engine / 'scenario-previews.json.gz').read_bytes())))
assert len(previews) == 30
han = {s['id']: f for s in previews for f in s['factions'] if f['id'] == 'han'}
assert set(han) == {'mainland184-02','mainland188-06'}
assert all(f['captain'] == '刘宏' and f['ruler_person_id'] == 'historical-han-ling' for f in han.values())
files = ['officer-paintings.js', 'assets/officer-biographies.json', 'events.js', 'locales/messages-ja.json']
for stem in ('ling','shao','xian'):
    files.append('assets/officers/historical-han-'+stem+'.webp')
files.append('assets/officers/later/historical-han-xian.webp')
hashes = {}
for file in files:
    raw = (site / file).read_bytes()
    assert raw == (Path('game') / file).read_bytes()
    hashes[file] = digest(raw)
assert not (site / 'docs/verification').exists()
print(json.dumps(dict(previews=len(previews), han=sorted(han), assets=hashes), indent=2))

"""Package the installed game. Check every changed path in the Web manifest."""
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, 'game')
import build_web

review = Path('build/art31/local/covers40/oil53').resolve()
edition = json.loads((review / 'edition.json').read_text())
assert len(edition['assets']) == 54
manifest = build_web.build(review / 'game')
shipped = 0
with ZipFile(review / 'images.zip.tmp', 'w') as archive:
    archive.write(review / 'edition.json', 'edition.json')
    for name, entry in edition['assets'].items():
        assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == entry['sha']
        archive.write(name, name)
        key = name.removeprefix('game/')
        if '/thumb/' in key:
            assert key not in manifest['files']
            continue
        assert manifest['files'][key]['sha256'] == entry['sha'], key
        shipped += 1
assert shipped == 44
with ZipFile(review / 'images.zip.tmp') as archive:
    assert archive.testzip() is None and len(archive.namelist()) == 55
    for name, entry in edition['assets'].items():
        assert hashlib.sha256(archive.read(name)).hexdigest() == entry['sha']
(review / 'images.zip.tmp').replace(review / 'images.zip')
print('Verified 44 Web files and 10 legacy thumbnails')

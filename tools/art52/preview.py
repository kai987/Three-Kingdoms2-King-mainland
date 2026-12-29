"""Build a private review copy with the normal game allowlist and manifest."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, 'game')
import build_web

review = Path('build/art31/local/covers40/oil52').resolve()
edition = json.loads((review / 'edition.json').read_text())
assert len(edition['assets']) == 54


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


# Use a separate copy; neither game/ nor the live deployment is touched.
with TemporaryDirectory(dir='build/art52') as temp:
    folder = Path(temp).resolve() / 'game'
    for shared in ("art", "gis", "source", "tools"):
        (folder.parent / shared).symlink_to(Path(shared).resolve(), target_is_directory=True)
    shutil.copytree('game', folder)
    for name, entry in edition['assets'].items():
        dest = Path(temp).resolve() / name
        assert dest.resolve().is_relative_to(folder / 'assets')
        assert digest(dest) == entry['base']
        source = review / entry['file']
        assert digest(source) == entry['sha']
        shutil.copyfile(source, dest)
    build_web.HERE = folder
    built = build_web.build(review / 'game')
    count = 0
    for name, entry in edition['assets'].items():
        key = name.removeprefix('game/')
        if '/thumb/' in key:
            assert key not in built['files']
            continue
        assert built['files'][key]['sha256'] == entry['sha'], key
        count += 1
    assert count == 44
    print(count, 'new Web assets in the game build')

with ZipFile(review / 'images.zip.tmp', 'w') as archive:
    archive.write(review / 'edition.json', 'edition.json')
    for name, entry in edition['assets'].items():
        archive.write(review / entry['file'], name)
with ZipFile(review / 'images.zip.tmp') as archive:
    assert archive.testzip() is None and len(archive.namelist()) == 55
    for name, entry in edition['assets'].items():
        assert hashlib.sha256(archive.read(name)).hexdigest() == entry['sha']
(review / 'images.zip.tmp').replace(review / 'images.zip')

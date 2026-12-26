"""One-way, byte-exact GIS source storage. No GIS libraries or game imports."""
import argparse
import hashlib
import os
import sys
import tempfile
import zipfile
from contextlib import ExitStack
from pathlib import Path

from catalog import LOCK, ROOT, check_pin

HOME = Path.home()
STORE = (HOME / 'Library/Application Support' if sys.platform == 'darwin' else
         Path(os.environ.get('XDG_DATA_HOME', HOME / '.local/share')))
ARCHIVE = STORE / 'Three-Kingdoms2-King-mainland' / 'gis' / 'physical-v1.zip'
BLOCK = 1024 * 1024
ELEVATIONS = LOCK.with_name('elevation-cache.sha256')
ELEVATION_PIN = '5ed31d1e975931b6027136905063f105e1e3dfd22cbc68f147721f7692420730'


def digest(stream, output=None):
    h = hashlib.sha256()
    while block := stream.read(BLOCK):
        h.update(block)
        if output is not None:
            output.write(block)
    return h.hexdigest()


def records():
    data = LOCK.read_bytes()
    check_pin(data)
    rows = {}
    for line in data.decode().splitlines()[1:]:
        sha, obj, paths, url = line.split('\t')
        rows[obj] = (sha, paths.split('|'), url)
    return data, rows


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def verify(archive, data, rows):
    require(not archive.is_symlink() and not archive.stat().st_mode & 0o222,
            'Use an independent read-only archive')
    with zipfile.ZipFile(archive) as bundle:
        require(bundle.namelist() == ['sources.tsv', *rows], 'Archive inventory mismatch')
        require(bundle.read('sources.tsv') == data, 'Archive contains another version')
        for obj, (sha, _, _) in rows.items():
            with bundle.open(obj) as raw:
                require(digest(raw) == sha, f'Archive mismatch: {obj}')


def source_file(root, path):
    p = root / path
    require(p.resolve() == p, f'Unexpected redirected cache path: {path}')
    return p


def publish(temp, dest):
    # An atomic no-replace publish. No links between the cache and the vault.
    os.link(temp, dest)
    temp.unlink()


def seal(archive, root, data, rows, fetch=False):
    if archive.exists() or archive.is_symlink():
        verify(archive, data, rows)
        return
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=archive.parent) as directory:
        temp = Path(directory) / 'sealed.zip'
        with zipfile.ZipFile(temp, 'x', compression=zipfile.ZIP_STORED) as bundle:
            bundle.writestr(zipfile.ZipInfo('sources.tsv'), data)
            for obj, (sha, paths, url) in rows.items():
                candidates = [source_file(root, name) for name in paths]
                src = next((p for p in candidates if p.is_file()), None)
                with ExitStack() as stack:
                    if src:
                        raw = stack.enter_context(src.open('rb'))
                    elif fetch:
                        import urllib.request
                        raw = stack.enter_context(urllib.request.urlopen(url, timeout=90))
                    else:
                        raise FileNotFoundError(f'No original for {obj}')
                    dest = stack.enter_context(bundle.open(zipfile.ZipInfo(obj), 'w'))
                    require(digest(raw, dest) == sha, f'Source mismatch: {obj}')
        temp.chmod(0o444)
        verify(temp, data, rows)
        publish(temp, archive)


def restore(archive, root, data, rows):
    verify(archive, data, rows)
    missing = []
    for obj, (sha, paths, _) in rows.items():
        for path in paths:
            dest = source_file(root, path)
            if dest.exists():
                with dest.open('rb') as f:
                    require(digest(f) == sha, f'Refusing to overwrite: {path}')
            else:
                missing.append((obj, sha, dest))
    with zipfile.ZipFile(archive) as bundle:
        for obj, sha, dest in missing:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
                temp = Path(folder) / 'copy'
                with bundle.open(obj) as raw, temp.open('xb') as f:
                    require(digest(raw, f) == sha, f'Bad copy: {obj}')
                publish(temp, dest)
    print('Restored missing cache files:', len(missing))


def guard(root, rows, before=False):
    # Map 5.48 downloads absent HydroRIVERS files in flow.py and pins them there.
    checked = 0
    # These are resampled working layers, never substitutes for the source DEM.
    heights = ELEVATIONS.read_bytes()
    require(hashlib.sha256(heights).hexdigest() == ELEVATION_PIN, 'Changed elevation receipt')
    for line in heights.decode().splitlines():
        sha, path = line.split('  ', 1)
        with source_file(root, path).open('rb') as raw:
            require(digest(raw) == sha, f'Drift in elevation cache: {path}')
        checked += 1
    for sha, paths, _ in rows.values():
        for path in paths:
            if not path.startswith(('build/m510/', 'build/m506/', 'build/m548/')):
                continue
            p = source_file(root, path)
            if before and path.startswith('build/m548/') and not p.exists():
                continue
            with p.open('rb') as raw:
                require(digest(raw) == sha, f'Drift in map input: {path}')
            checked += 1
    # The renderer opens the expanded shapefile. Verify that copy too.
    eco = root / 'build/m506'
    with zipfile.ZipFile(eco / 'Ecoregions2017.zip') as bundle:
        for ext in ('shp', 'shx', 'dbf', 'prj'):
            name = 'Ecoregions2017.' + ext
            with bundle.open(name) as raw, source_file(root, 'build/m506/eco/' + name).open('rb') as f:
                require(digest(raw) == digest(f), f'Drift in {name}')
            checked += 1
    print('Verified physical inputs in the drawing cache:', checked)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=['seal', 'verify', 'restore', 'before', 'after'])
    parser.add_argument('--fetch', action='store_true', help='Allow downloading missing sources for seal')
    args = parser.parse_args()
    if args.fetch and args.operation != 'seal':
        parser.error('Only seal supports --fetch')
    data, rows = records()
    if args.operation in ('before', 'after'):
        if ARCHIVE.exists() or ARCHIVE.is_symlink():
            verify(ARCHIVE, data, rows)
        guard(ROOT, rows, before=args.operation == 'before')
        return
    if args.operation == 'seal':
        seal(ARCHIVE, ROOT, data, rows, args.fetch)
    elif args.operation == 'verify':
        verify(ARCHIVE, data, rows)
    else:
        restore(ARCHIVE, ROOT, data, rows)
    print('Verified archive:', len(rows), 'objects,', ARCHIVE.stat().st_size, 'bytes')
    print(ARCHIVE)


if __name__ == '__main__':
    main()

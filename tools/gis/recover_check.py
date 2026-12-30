"""Recover the complete archive into disposable, independent working caches."""
from pathlib import Path
from tempfile import TemporaryDirectory

from physical import ARCHIVE, ROOT, digest, guard, records, require, restore, verify


def main():
    data, rows = records()
    verify(ARCHIVE, data, rows)
    with ARCHIVE.open('rb') as f:
        before = digest(f)
    with TemporaryDirectory(dir=ROOT / 'build') as scratch:
        root = Path(scratch)
        restore(ARCHIVE, root, data, rows)
        files = 0
        for sha, paths, _ in rows.values():
            for name in paths:
                path = root / name
                with path.open('rb') as f:
                    require(digest(f) == sha and path.stat().st_nlink == 1, name)
                files += 1
        print('Recovered independently and matched:', files)
        # Corrupt a working copy. Simulate game map edits in the same workspace.
        (root / 'build/m548/water.tif').write_bytes(b'edited simulation')
        (root / 'build/m510/lakes.zip').write_bytes(b'edited lakes')
        try:
            restore(ARCHIVE, root, data, rows)
        except ValueError as exc:
            require(str(exc) == 'Refusing to overwrite: build/m510/lakes.zip', exc)
            print('Expected refusal:', exc)
        else:
            raise AssertionError('cache drift ignored')
        # Check the actual drawing guard in the scratch tree before the ECO check.
        for name in ['m426/height.raw', 'm507/height.bin', 'm510/height.raw']:
            dst = root / 'build' / name
            dst.parent.mkdir(exist_ok=True)
            # Use independent files, never hard links to the production cache.
            with (ROOT / 'build' / name).open('rb') as src, dst.open('xb') as out:
                digest(src, out)
        try:
            guard(root, rows, before=True)
        except ValueError as exc:
            require(str(exc) == 'Drift in map input: build/m510/lakes.zip', exc)
            print('Expected guard stop:', exc)
        else:
            raise AssertionError('map preflight accepted altered source')
    with ARCHIVE.open('rb') as f:
        require(digest(f) == before, 'Archive changed')
    print('Unchanged physical-v1.zip SHA-256', before)


if __name__ == '__main__':
    main()

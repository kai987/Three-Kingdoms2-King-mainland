"""Verify every archived observation and recover the comparison in a clean folder."""
import gzip
import json
import sys
from pathlib import Path
from hashlib import sha256
import compare


def files():
    for name in ('pilot', 'runs'):
        for line in (compare.out / (name + '.sha256')).read_text().splitlines():
            signature, filename = line.split()
            path = Path(filename)
            if name == 'runs':
                path = compare.folder/path
            yield path, signature


def archive():
    snapshot = compare.out / 'observations.json.gz'
    capture = sys.argv[1:] == ['--capture']
    raw = {} if capture else json.loads(gzip.decompress(snapshot.read_bytes()))
    expected = dict(files())
    for path, signature in expected.items():
        if capture:
            src = compare.folder/'final'/path.name if path.parent.name=='control-549' else path
            raw[str(path)] = src.read_text()
        assert sha256(raw[str(path)].encode()).hexdigest() == signature, path
    assert set(raw) == set(map(str, expected))
    if capture:
        snapshot.write_bytes(gzip.compress(json.dumps(raw,sort_keys=True,ensure_ascii=False).encode(),mtime=0))
    else:
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            docs = compare.out
            compare.out = Path(folder)/'map-549'
            compare.out.mkdir()
            (Path(folder)/'map-547').symlink_to((docs.parent/'map-547').resolve(),target_is_directory=True)
            for path in expected:
                if path.parent.name in ('control-549','final-549'):
                    dest = Path(folder)/path
                    dest.parent.mkdir(exist_ok=True,parents=True)
                    dest.write_text(raw[str(path)])
            compare.folder = Path(folder)/compare.folder
            compare.compare('control-549')
            for name in ('comparison.tsv','changes.tsv','stops.tsv','runs.sha256'):
                assert (docs/name).read_bytes() == (compare.out/name).read_bytes(), name


if __name__ == '__main__':
    archive()

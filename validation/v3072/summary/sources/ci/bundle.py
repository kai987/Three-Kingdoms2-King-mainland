"""Preserve the CI records consumed by the audit compactly and without the release artifact."""
from argparse import ArgumentParser
from gzip import GzipFile
import json
from pathlib import Path
import tarfile


def bundle(source, target):
    names = ('jobs', 'test-plan', 'verified', 'browser-summary', 'campaign-timings', 'soak', 'soak-parity',
             'github-run.json', 'github-artifacts.json', 'expected-scope.json', 'node-test-files.txt',
             'collected-job-excerpts.log', 'resupply.log')
    regular = []
    for item in names:
        path = source/item
        if path.is_dir():
            files = sorted(child for child in path.rglob('*') if child.is_file())
            if not files:
                raise ValueError(f'No CI records in {item}')
            regular.extend(files)
        else:
            regular.append(path)
    for path in regular:
        if not path.is_file() or path.is_symlink():
            raise ValueError(f'Missing or non-regular CI evidence: {path}')
    with target.open('xb') as handle, GzipFile(fileobj=handle, filename='', mtime=0, mode='wb') as compressed:
        with tarfile.open(fileobj=compressed, mode='w|') as output:
            for path in regular:
                ident = path.relative_to(source)
                entry = output.gettarinfo(str(path), arcname=ident.as_posix())
                entry.uid = entry.gid = entry.mtime = 0
                entry.uname = entry.gname = ''
                entry.mode = 0o644
                with path.open('rb') as file:
                    output.addfile(entry, file)
    with tarfile.open(target) as archived:
        mapped = [entry.name for entry in archived]
        if mapped != [path.relative_to(source).as_posix() for path in regular]:
            raise ValueError('CI evidence names differ after reading the archive')
        for path, entry in zip(regular, archived.getmembers(), strict=True):
            if archived.extractfile(entry).read() != path.read_bytes():
                raise ValueError(f'CI copy differs: {entry.name}')
    print(json.dumps(dict(files=len(regular), bytes=target.stat().st_size)))


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('target', type=Path)
    options = parser.parse_args()
    bundle(options.source, options.target)

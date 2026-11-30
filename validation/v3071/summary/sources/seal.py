"""Verify every archived file against a non-circular index and SHA-256 manifest."""
from argparse import ArgumentParser
from hashlib import file_digest
import json
from pathlib import Path


def hexdigest(path):
    with path.open('rb') as handle:
        return file_digest(handle, 'sha256').hexdigest()


def seal(root, write):
    index, sums = root / 'summary/checks/file-index.json', root / 'SHA256SUMS.txt'
    data = []
    for item in sorted(root.rglob('*')):
        if item.is_file() and item not in (sums, index):
            if item.is_symlink():
                raise ValueError(f'Archive includes a symbolic link: {item}')
            data.append(dict(path=item.relative_to(root).as_posix(), bytes=item.stat().st_size, sha256=hexdigest(item)))
    index_contents = json.dumps(dict(excluded=['SHA256SUMS.txt', 'summary/checks/file-index.json'],
                                    files=data), indent=2, ensure_ascii=False) + '\n'
    if write:
        index.write_text(index_contents, encoding='utf-8')
    if index.read_text(encoding='utf-8') != index_contents:
        raise ValueError('A file is missing or differs from the index')
    values = [(row['path'], row['sha256']) for row in data]
    values.append((index.relative_to(root).as_posix(), hexdigest(index)))
    expected = ''.join(f'{sha}  {path}\n' for path, sha in sorted(values))
    if write:
        sums.write_text(expected, encoding='utf-8')
    if sums.read_text(encoding='utf-8') != expected:
        raise ValueError('Checksum manifest mismatch')
    print(f'{len(data)} indexed files and {len(values)} verified checksums')


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('--write', action='store_true')
    args = cli.parse_args()
    seal(Path(__file__).resolve().parents[2], args.write)

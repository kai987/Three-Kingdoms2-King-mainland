"""Check exact archive paths, sizes, byte digests and the detached checksum list."""
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath

root = Path(__file__).resolve().parents[2]
document = json.loads((root / 'file-index.json').read_bytes())
index = document['files']
exclusions = {'file-index.json', 'SHA256SUMS.txt'}
actual = {path.relative_to(root).as_posix() for path in root.rglob('*') if path.is_file()}
if document['schema'] != 'tk2-v3073-archive-index-v1' or actual != set(index) | exclusions:
    raise SystemExit('Archive file inventory differs')
expected = {}
for name, row in index.items():
    relative = PurePosixPath(name)
    if relative.is_absolute() or '..' in relative.parts:
        raise SystemExit('Unsafe archive file name')
    path = root / name
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    if row != {'bytes':len(raw),'sha256':digest}:
        raise SystemExit('Archive digest differs for ' + name)
    expected[name] = digest
expected['file-index.json'] = sha256((root / 'file-index.json').read_bytes()).hexdigest()
manifest = (root / 'SHA256SUMS.txt').read_text(encoding='utf8')
if manifest != ''.join(f'{expected[name]}  {name}\n' for name in sorted(expected)):
    raise SystemExit('Detached checksum list differs')
print(f'{len(index)} files and the index verified.')

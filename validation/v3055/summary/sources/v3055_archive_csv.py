"""Use the archive's LF line endings for already-derived, single-line CSV rows."""
from pathlib import Path
import sys

for name in sys.argv[1:]:
    file=Path(name)
    if file.suffix!='.csv':
        raise ValueError(f'Expected a generated CSV: {file}')
    content=file.read_bytes()
    normalized=content.replace(b'\r\n',b'\n')
    if b'\r' in normalized:
        raise ValueError(f'Unexpected carriage return: {file}')
    if normalized!=content:
        file.write_bytes(normalized)

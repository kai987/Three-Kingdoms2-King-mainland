"""Reconstruct the four timing inputs offline."""
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from weights import measure, ROOT, JOBS

HERE = Path(__file__).resolve().parent
rows = json.loads(gzip.decompress((HERE / 'weights-929.json.gz').read_bytes()))
if set(rows) != set(JOBS):
    raise ValueError('Missing browser timing source')
with TemporaryDirectory() as temp:
    for key in JOBS:
        (Path(temp) / (key + '.log')).write_text('\n'.join(rows[key]) + '\n')
    if measure(Path(temp)) != json.loads((ROOT / 'tools/ci/spot-weights.json').read_text()):
        raise ValueError('Browser weights differ from the previous run')
print('Matched all 66 Playwright timing inputs from #929.')

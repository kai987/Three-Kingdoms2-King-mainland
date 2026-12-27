"""Check the static campaign bundle and optionally an independent art export."""
import gzip
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'source'))
from remake.preview_transport import unpack

web = Path(sys.argv[1])
runtime = web / 'runtime'
with zipfile.ZipFile(runtime / 'python.zip') as engine:
    config = 'game/config/campaigns/youzhou-openings.json'
    assert engine.read(config) == (ROOT / config).read_bytes()
    for name in ('youzhou', 'family_portraits', 'households', 'campaign', 'history_arc'):
        key = f'source/remake/{name}.py'
        assert engine.read(key) == (ROOT / key).read_bytes(), key
rows = unpack(json.loads(gzip.decompress((runtime / 'scenario-previews.json.gz').read_bytes())))
expected = json.loads((ROOT / 'docs/verification/youzhou-kin/verified.json').read_bytes())
assert [(row['id'], row['map_names']['yan']) for row in rows] == [(r[0], r[2]) for r in expected['labels']]
for row, (_, label, _) in zip(rows, expected['labels']):
    assert next(site for site in row['map_cities'] if site['id'] == 'yan')['name'] == label
opening = next(row for row in rows if row['id'] == 'mainland184-02')
assert opening['initial_owners']['yan'] == 'han' and opening['initial_owners']['fanyang'] == 'shu'
assets = [f'frontier/kin-{n}.webp' for n in range(97, 361)]
assets.extend(f'event-scenes/historical-arc-{kind}.webp' for kind in ('zhuo','zoujing','guangyang','zhoumu'))
for name in assets:
    raw = (ROOT / 'game/assets' / name).read_bytes()
    assert (web / 'assets' / name).read_bytes() == raw, name
    if len(sys.argv) > 2:
        assert (Path(sys.argv[2]) / name).read_bytes() == raw, name
print(len(rows), 'static previews,', len(assets), 'matching game images')

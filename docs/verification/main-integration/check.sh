#!/bin/bash
# Run at the repository root. The unchanged scenario files are shared read-only.
set -euo pipefail
folder=docs/verification/main-integration
mkdir -p build/main-integration
work=$(mktemp -d build/main-integration/check.XXXXXX)
trap 'rm -rf -- "$work"' EXIT
git archive 6c52ed418b23364170fd2e60c0489a98479f0857 source/remake | tar -xf - -C "$work"
ln -s "$PWD/game" "$work/game"
PYTHONPATH="$work/source" python3 -B "$folder/replay.py" >"$work/before.json"
git archive c994c48e5519eca414f498a334bf3c4f11eb5099 source/remake | tar -xf - -C "$work"
PYTHONPATH="$work/source" python3 -B "$folder/replay.py" >"$work/after.json"
PYTHONPATH=source python3 -B "$folder/replay.py" --court-policy >"$work/current.json"
cmp "$folder/before.json" "$work/before.json"
cmp "$folder/after.json" "$work/after.json"
cmp "$folder/current.json" "$work/current.json"
python3 - "$work" <<'PY'
import json
from pathlib import Path
import sys
root = Path(sys.argv[1])
before, after = [json.loads((root / f'{version}.json').read_bytes()) for version in ('before','after')]
current = json.loads((root / 'current.json').read_bytes())
for key in ('court-core', 'court-world'):
    row = current['cases'][key]
    assert row['view'] != row['prior_view']
    row['view'] = row.pop('prior_view')
assert current == after
assert len(before['cases']) == len(after['cases']) == 6
for key, row in after['cases'].items():
    old = before['cases'][key]
    assert old.pop('catalogs') == (2 if key.startswith('original') else int(key.startswith('youzhou')))
    assert row.pop('catalogs') == int(not key.startswith('court'))
assert after == before
print('Six matching states and saves. Catalog rebuilds 6 -> 4. Only three new library policies in court views.')
PY

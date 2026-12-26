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
PYTHONPATH=source python3 -B "$folder/replay.py" >"$work/after.json"
cmp "$folder/before.json" "$work/before.json"
cmp "$folder/after.json" "$work/after.json"
python3 - "$work" <<'PY'
import json
from pathlib import Path
import sys
root = Path(sys.argv[1])
before, after = [json.loads((root / f'{version}.json').read_bytes()) for version in ('before','after')]
assert len(before['cases']) == len(after['cases']) == 6
for key, row in after['cases'].items():
    old = before['cases'][key]
    assert old.pop('catalogs') == (2 if key.startswith('original') else int(key.startswith('youzhou')))
    assert row.pop('catalogs') == int(not key.startswith('court'))
assert after == before
print('Six matching views, states and saves. Catalog rebuilds 6 -> 4.')
PY

#!/bin/sh
set -eu
export PYTHONPATH=source:tests:${PYTHONPATH:-} PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
B=build/kin53
mkdir -p "$B" build/realm47
node tools/realm47/options.cjs
cmp docs/verification/kin51/options.json build/realm47/options.json
python3 tools/kin53/selection.py >"$B/selection.txt"
python3 tools/kin53/borders.py >"$B/borders.txt"
python3 -m unittest test_remake_family_ai >"$B/family.txt" 2>&1
python3 tools/scenario-history/ruler_audit.py --check >"$B/ruler.txt"
python3 tools/scenario-history/retainer_audit.py --check >"$B/retainer.txt"
for file in tests/test_remake_*.cjs; do
  echo "RUN $file"
  node "$file"
done >"$B/javascript.txt" 2>&1

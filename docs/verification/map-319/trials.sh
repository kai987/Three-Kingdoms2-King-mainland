#!/bin/bash
# Optional, after replay. Run against copies, never change the live game.
set -euo pipefail
d=docs/verification/map-319
b=build/m319
for kind in pilot second; do
  patch -s -o "$b/$kind-fit.cjs" game/map-road-fit.js < "$d/$kind.diff"
  node "$d/preview.cjs" "$kind" > "$b/$kind.log"
  python3 -B "$d/compare.py" "$kind"
  python3 -B "$d/near.py" "$kind" > "$b/$kind-near.tsv"
  python3 -B "$d/bridges.py" "$kind" > "$b/$kind-bridges.json"
done
node "$d/crossings.cjs" second second > "$b/second-crossings.txt"
shasum -a 256 -c "$d/trials.sha256"

#!/bin/bash
# Optional, after replay. Run against copies, never change the live game.
set -euo pipefail
d=docs/verification/map-320
b=build/m320
source="$b/base-tree/game/map-road-fit.js"
for kind in pilot second; do
  patch -s -o "$b/$kind-fit.cjs" "$source" < "$d/$kind.diff"
  source="$b/$kind-fit.cjs"
  node "$d/preview.cjs" "$kind" > "$b/$kind.log"
  python3 -B "$d/compare.py" "$kind"
  python3 -B "$d/near.py" "$kind" > "$b/$kind-near.tsv"
  python3 -B "$d/bridges.py" "$kind" > "$b/$kind-bridges.json"
done
shasum -a 256 -c "$d/trials.sha256"

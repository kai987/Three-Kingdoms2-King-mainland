#!/bin/bash
set -euo pipefail
d=docs/verification/map-318
b=build/m318
for name in pilot second preview; do
  patch -s -o "$b/$name-fit.cjs" game/map-road-fit.js < "$d/$name.diff"
done
sed 's/>\.75\&\&!field.corridor/>.15\&\&!field.corridor/g' "$b/second-fit.cjs" > "$b/ridge-fit.cjs"
for stage in pilot second ridge preview triple; do
  node "$d/preview.cjs" "$stage" > "$b/$stage.log"
  if [[ "$stage" != pilot ]]; then
    status=0
    python3 -B "$d/compare.py" "$stage" > "$b/$stage-compare.log" 2>&1 || status=$?
    if [[ "$stage" == ridge ]]; then
      test "$status" = 1 && grep -q disconnected "$b/$stage-compare.log" || exit 1
    else
      test "$status" = 0
    fi
  fi
  status=0
  python3 -B "$d/bridges.py" "$stage" > "$b/$stage-bridges.json" 2> "$b/$stage-bridges.log" || status=$?
  if [[ "$stage" == pilot ]]; then
    test "$status" = 1 && grep -q '1121.207' "$b/$stage-bridges.log" || exit 1
  else
    test "$status" = 0
  fi
done
shasum -a 256 -c "$d/trials.sha256"

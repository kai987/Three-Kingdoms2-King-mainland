#!/bin/bash
# Run from the delivered checkout. All regenerated survey data stay under build.
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
export PYTHONPATH="$PWD/tests:$PYTHONPATH" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 RAYON_NUM_THREADS=1
b=build/m556
d=docs/verification/map-556
t=tools/map-556
mkdir -p "$b/replay" build/m555
run(){ nice -n 15 "$@"; }
run shasum -a256 -c "$d/inputs.sha256" >"$b/input-check.log"
run shasum -a256 -c "$d/SHA256SUMS" >"$b/output-check.log"
run python3 tools/gis/physical.py before
export MAP_556_OUT="$b/replay"
for name in atlas publish verify;do run python3 "$t/$name.py";done
for name in survey.gpkg navigation.tsv topology.tsv;do cmp "$MAP_556_OUT/$name" "$d/$name";done
cmp "$MAP_556_OUT/map-survey.js" game/map-survey.js
unset MAP_556_OUT
run bash tools/map-545/check.sh
run python3 tools/map-554/verify.py --installed
run python3 tools/map-555/compile.py --check
run python3 tools/map-555/audit.py
for name in calendar openings; do cmp "build/m555/$name.tsv" "docs/verification/map-555/$name.tsv";done
run python3 -I -S -B game/build_web.py --output "$b/web"
run python3 tools/map-554/manifest.py --bundle "$b/web"
run python3 "$t/bundle.py"
run python3 tools/gis/physical.py after
if [[ $# != 2 ]]; then
  echo 'Supply a fresh local game URL ending in #map5=liaokou and a local survey URL ending in /map556/.' >&2
  exit 2
fi
run node "$t/browser.cjs" "$1"
run node "$t/page-test.cjs" "$2"

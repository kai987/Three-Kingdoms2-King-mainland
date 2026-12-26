#!/bin/bash
# Read-only with respect to the live map and frozen source archive.
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
export PYTHONDONTWRITEBYTECODE=1 VECLIB_MAXIMUM_THREADS=1 RAYON_NUM_THREADS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
d=docs/verification/map-551
mkdir -p build/m551
shasum -a 256 -c "$d/SHA256SUMS" > build/m551/checks.log
nice -n 15 shasum -a 256 -c "$d/inputs.sha256" >> build/m551/checks.log
bash -n tools/map-548/replay.sh
nice -n 15 python3 -B tools/gis/catalog.py
nice -n 15 python3 -B tools/gis/test_physical.py
nice -n 15 python3 -B tools/gis/physical.py before
nice -n 15 python3 -B tools/map-551/inspect_water.py
nice -n 15 python3 -B tools/map-551/climate.py
for name in index.html climate.tsv; do cmp "$d/$name" "build/m551/$name"; done
nice -n 15 node tools/map-551/browser.cjs
nice -n 15 python3 -B tools/gis/physical.py after
if [[ "${1:-}" == --recover-check ]]; then
  nice -n 15 python3 -B tools/gis/recover_check.py
fi

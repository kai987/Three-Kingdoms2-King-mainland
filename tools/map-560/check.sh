#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 RAYON_NUM_THREADS=1
d=docs/verification/map-560
b=build/m560
mkdir -p "$b"
shasum -a256 -c "$d/inputs.sha256"
# Reuse the fixed game and survey views, including the static browser build.
bash tools/map-559/check.sh >"$b/check.log" 2>&1
cp build/m559/atlas/titles.tsv "$b/signs.tsv"
source tools/map-502/env.sh
nice -n 15 python3 tools/map-560/centres.py >"$b/match.log"
nice -n 15 python3 tools/map-560/land.py >"$b/land.log"
for f in signs.tsv distances.tsv match.log land.log; do cmp "$b/$f" "$d/$f"; done
shasum -a256 -c "$d/SHA256SUMS"

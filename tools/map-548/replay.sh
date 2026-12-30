#!/bin/bash
# Run from the repository root after the 5.44/5.45 survey prerequisites.
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1 MAP_JOBS="${MAP_JOBS:-2}"
t=tools/map-548
b=build/m548
d=docs/verification/map-548
mkdir -p "$b"/{raw,tiles} "$d" build/route-art
run(){ nice -n 15 "$@"; }
run python3 -B tools/gis/physical.py before
# Keep the common, permanent-road clearance layer and apron shader.
run python3 tools/map-512/reserve.py --permanent
run python3 tools/map-512/compile.py
for stage in flow ecology prepare rivers outlets renderer atlas audit; do
    run python3 -u "$t/$stage.py" | tee "$b/$stage.log"
done
run python3 tools/map-544/verify.py | tee "$b/march.log"
run node tools/map-544/worker.cjs | tee -a "$b/march.log"
cp docs/verification/map-544/epochs.tsv "$d/epochs.tsv"
run "$b/draw" {0..195} 2>"$b/render.log"
run node "$t/encode.cjs" | tee "$b/encoded-final.log"
run python3 -B tools/gis/physical.py after
if [[ "${1:-}" == --install ]]; then
    run python3 "$t/install.py"
    run bash tools/map-545/check.sh | tee "$b/maps-final.log"
    run python3 -m unittest discover -s tests -p 'test_remake_*march*.py'
    run python3 -m unittest discover -s tests -p 'test_remake_world_campaign.py'
fi

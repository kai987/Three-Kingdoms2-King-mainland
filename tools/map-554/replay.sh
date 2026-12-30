#!/bin/bash
# Recompute from the 5.48 terrain cache and the 5.53 climate inputs.
# The checked-in assets, GIS and archived tables are never overwritten.
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
export PYTHONPATH="$PWD/tests:$PYTHONPATH" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 RAYON_NUM_THREADS=1
export MAP_JOBS="${MAP_JOBS:-1}"
b=build/m554
d=docs/verification/map-554
t=tools/map-554
mkdir -p "$b/replay"
run(){ nice -n 15 "$@"; }
unset MAP_554_OUT
run shasum -a256 -c "$d/SHA256SUMS" >"$b/delivery.log"
run python3 "$t/verify.py" --installed
if [[ "${1:-}" == --installed ]]; then
    run bash tools/map-545/check.sh
    exit
fi
run python3 tools/gis/physical.py before
run shasum -a256 -c "$d/inputs.sha256" >"$b/inputs.log"
export MAP_554_OUT="$b/replay"
run python3 "$t/areas.py"
run python3 "$t/water.py" --build
for n in panels.txt probes.tsv; do cmp "$d/$n" "$b/$n"; done
run python3 "$t/ports.py"
run python3 "$t/network.py"
for n in channels.geojson water.tif world.gpkg ports.tsv network.tsv; do cmp "$d/$n" "$MAP_554_OUT/$n"; done
run python3 tools/map-553/compile.py
run python3 "$t/render.py"
run python3 "$t/seams.py"
run node "$t/encode.cjs"
run python3 "$t/verify.py"
for n in seams.tsv assets.tsv water-checks.tsv; do cmp "$d/$n" "$MAP_554_OUT/$n"; done
unset MAP_554_OUT
run python3 tools/gis/physical.py after
run python3 tools/map-544/verify.py
run node tools/map-544/worker.cjs
run bash tools/map-545/check.sh
run python3 "$t/page.py" "$b/page"
run python3 -I -S -B game/build_web.py --output "$b/web"
run python3 "$t/manifest.py" --bundle "$b/web"

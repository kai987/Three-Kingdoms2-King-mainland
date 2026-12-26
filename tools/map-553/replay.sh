#!/bin/bash
# Use the same GIS and browser dependencies as Map 5.48. Nothing is deployed.
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
export PYTHONPATH="$PWD/tests:$PYTHONPATH"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 RAYON_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1 MAP_JOBS="${MAP_JOBS:-2}"
b=build/m553
d=docs/verification/map-553
t=tools/map-553
mkdir -p "$b"/{climate,spring,summer,winter}
run(){ nice -n 15 "$@"; }
run python3 tools/gis/physical.py before
for key in tavg prec tmin; do
    file="wc2.1_10m_$key.zip"
    if [[ ! -f "$b/climate/$file" ]]; then
        curl -fSL --retry 2 "https://geodata.ucdavis.edu/climate/worldclim/2_1/base/$file" -o "$b/climate/$file"
    fi
done
grep 'build/m553/climate/' "$d/inputs.sha256" | run shasum -a 256 -c
run python3 "$t/climate.py"
cmp "$b/normals.py" source/remake/world_normals.py
run shasum -a 256 -c "$d/inputs.sha256" >"$b/inputs.log"
run python3 "$t/compile.py"
run "$b/draw" {0..195} 2>"$b/render.log"
run node "$t/encode.cjs" | tee "$b/encode.log"
run python3 tools/gis/physical.py after
for file in assets seams monthly; do cmp "$d/$file.tsv" "$b/$file.tsv"; done
if [[ "${1:-}" == --install ]]; then
    run python3 "$t/install.py"
fi
run python3 "$t/openings.py" >"$b/openings.log"
run python3 "$t/weather.py" >"$b/weather.log"
for file in openings exposure; do cmp "$d/$file.tsv" "$b/$file.tsv"; done
run sh "$t/checks.sh"
run node "$t/browser.cjs"
run node "$t/preview.cjs"
run python3 "$t/samples.py"
run node "$t/preview-test.cjs"
cmp "$b/samples.tsv" "$d/samples.tsv"
run python3 -I -S -B game/build_web.py --output "$b/web"
run python3 "$t/pack.py" "$b/web"
run shasum -a 256 -c "$d/SHA256SUMS" >"$b/verified.log"

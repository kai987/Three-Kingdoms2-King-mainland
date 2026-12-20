#!/bin/sh
set -eu
export PYTHONPATH=source:game:tests NODE_PATH="$PWD/tools/browser-tests/node_modules"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
mkdir -p build/m221
verify() {
    echo "$*"
    "$@" >build/m221/last-check.log || { cat build/m221/last-check.log; exit 1; }
    echo OK
}
verify python3 -B game/build_campaigns.py --check
verify python3 -B game/build_history.py --check
verify python3 -B game/build_canals.py --check
verify node game/build_route_geometry.cjs --output build/m221/geometry.verify.json
verify cmp build/m221/geometry.verify.json game/config/route-geometry.json
verify node game/build_map_bridges.cjs --geographic --check
verify node game/render_regional_map.cjs --check
verify node game/render_seasons.cjs --check
verify python3 -B game/build_geography.py build/m221 --check

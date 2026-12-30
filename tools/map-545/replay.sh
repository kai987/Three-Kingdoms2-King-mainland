#!/bin/bash
# Run serially from the repository root.
set -eo pipefail
source tools/map-502/env.sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 UV_THREADPOOL_SIZE=1
node tools/map-545/survey.cjs before
python3 -B tools/map-545/history.py before
python3 -B tools/map-545/counties.py
python3 -B tools/map-545/frontier.py
python3 -B tools/map-545/atlas.py
cp build/m545/{terrain-districts,divisions}.geojson game/config/atlas/
python3 -B tools/map-545/compile.py
python3 -B game/build_history.py --check
node tools/map-545/survey.cjs after
python3 -B tools/map-545/history.py after
python3 -B tools/map-545/publish.py

#!/bin/bash
set -eo pipefail
cd "$(dirname "$0")/../.."
export PYTHONPATH=source:tests PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
source tools/map-502/env.sh
mkdir -p build/shore
d=docs/verification/shore
if [[ ${1:-} == --rebuild ]]; then
    shasum -a 256 -c "$d/inputs.sha256"
    for stage in derive passage markets openings; do
        nice -n 15 python3 "tools/shore/$stage.py"
    done
fi
nice -n 15 python3 -B -m unittest test_remake_island_weather test_remake_production_trade test_remake_regional_market \
    test_remake_world_campaign test_remake_route_timing test_remake_survey_march test_remake_faction_counts \
    test_remake_rim test_remake_india test_remake_coastal_passage test_remake_world_climate test_remake_xiyu
nice -n 15 bash tools/map-545/check.sh
nice -n 15 python3 tools/shore/audit.py
if [[ ${2:-} == --full ]]; then
    mkdir -p build/m555
    nice -n 15 python3 tools/map-555/compile.py --check
    nice -n 15 python3 tools/map-555/audit.py
    nice -n 15 python3 -B game/build_web.py --output build/shore/web
    nice -n 15 python3 tools/shore/audit.py build/shore/web
    bash tools/shore/browser.sh
fi

#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONPATH=source:tests PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
d=docs/verification/map-565
b=build/m565
mkdir -p "$b"
shasum -a 256 -c "$d/inputs.sha256" >"$b/inputs.log"
python3 -B game/build_history_arc.py --check
nice -n 15 python3 tools/map-565/check.py >"$b/openings.tsv"
cmp "$b/openings.tsv" "$d/openings.tsv"
for name in officer_paintings portraits events dialogue i18n_runtime civil_staff world_chart map_harbours map_sailing; do
 nice -n 15 node "tests/test_remake_$name.cjs"
done
nice -n 15 python3 -B -m unittest test_remake_ci_shards test_remake_web_build.EventSceneStaticBoundaries test_remake_world_campaign test_remake_india test_remake_xiyu test_remake_history_arc test_remake_diplomacy test_remake_civil_staff test_remake_message_locales
bash tools/map-565/browser.sh

#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONPATH=source:tests PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
source tools/map-502/env.sh
d=docs/verification/map-566
b=build/m566
mkdir -p "$b"
shasum -a 256 -c "$d/inputs.sha256" >"$b/inputs.log"
if [[ ${1:-} == --rebuild ]]; then
  shasum -a 256 -c "$d/terrain.sha256" >"$b/terrain.log"
  nice -n 17 python3 tools/map-566/derive.py >"$b/derive.log"
  nice -n 17 node tools/map-566/art.cjs
  shasum -a 256 -c "$d/inputs.sha256" >"$b/rebuilt.log"
fi
python3 -B game/build_history_arc.py --check
nice -n 17 python3 -B game/build_campaigns.py --check
nice -n 17 python3 -B tools/scenario-history/ruler_audit.py --check
nice -n 17 python3 -B tools/scenario-history/retainer_audit.py --check
nice -n 17 python3 -B -m unittest test_remake_route_timing
nice -n 17 python3 tools/map-566/check.py >"$b/openings.tsv"
cmp "$b/openings.tsv" "$d/openings.tsv"
for name in officer_paintings portraits preview_factions events dialogue i18n_runtime civil_staff world_chart road_paths rim map_harbours map_sailing map_survey; do
 nice -n 17 node "tests/test_remake_$name.cjs"
done
nice -n 17 python3 -B -m unittest test_remake_world_campaign test_remake_india test_remake_world_climate test_remake_jin_opening \
 test_remake_coastal_passage test_remake_rim test_remake_ci_shards test_remake_web_build.EventSceneStaticBoundaries \
 test_remake_island_weather test_remake_xiyu test_remake_survey_march test_remake_faction_counts
nice -n 17 python3 -B -m unittest test_remake_diplomacy test_remake_message_locales test_remake_view_transport test_remake_civil_staff
bash tools/map-566/browser.sh

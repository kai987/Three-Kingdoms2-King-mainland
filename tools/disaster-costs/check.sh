#!/bin/bash
# From the repository root, use the same Python and Node versions as the game.
set -euo pipefail
export PYTHONPATH=source:tests${PYTHONPATH:+:$PYTHONPATH} PYTHONDONTWRITEBYTECODE=1
out=build/disaster-costs/verification
reference=docs/verification/disaster-costs
mkdir -p "$out"
python3 -B tools/disaster-costs/audit.py "$out"
python3 -B tools/disaster-costs/turns.py "$out"
for file in pairs openings unmatched controls turns receipts; do
  cmp "$out/$file.tsv" "$reference/$file.tsv"
done
python3 -B -m unittest test_remake_{disaster_costs,facilities,city_development,disaster_response,coastal_passage,seismic_recovery,refugees,events,seismic_damage,economy_supply_events}
python3 -B -m unittest test_remake_{grain_recovery,grain_relief,message_locales,locales,browser_runtime,default_scenario,session_cache,ci_shards,youzhou} \
  test_remake_web_build.WebReleaseArtifact.{test_python_paths_and_previews,test_html_asset_versions_match_the_exact_release_files}
for name in facilities events capacity_ui map_disasters economy_supply_events development_supply_ui command_books dialogue; do
  node "tests/test_remake_$name.cjs"
done
bash tools/disaster-costs/browser.sh
python3 -B game/build_web.py --output build/disaster-costs/web

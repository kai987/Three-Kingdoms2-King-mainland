#!/bin/bash
# Run from the repository root with the project's Python and Node environments.
set -euo pipefail
export PYTHONPATH=source:tests${PYTHONPATH:+:$PYTHONPATH} PYTHONDONTWRITEBYTECODE=1
python3 -B game/build_history_arc.py --check
python3 -B -m unittest test_remake_{youzhou,households,history_arc,commandery_history,faction_palette,historical_scenarios,world_campaign,civil_staff_campaign,map_presentation,session_cache,browser_runtime,default_scenario,message_locales,locales} test_remake_web_build.EventSceneStaticBoundaries test_remake_web_build.WebReleaseArtifact.test_python_paths_and_previews
python3 -B tools/youzhou-kin/verify.py
for name in events dialogue portraits loading_cover preview_factions strategy civil_staff; do
    node "tests/test_remake_$name.cjs"
done
bash tools/map-545/check.sh

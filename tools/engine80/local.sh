#!/usr/bin/env bash
set -eu
source tools/map-502/env.sh
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
export PYTHONPATH="$PWD/source:$PWD:$PWD/tests:$PWD/tools/shore:$PWD/tools/river-oil:$PWD/tools/map-558:$PYTHONPATH"
export NODE_PATH="$PWD/tools/browser-tests/node_modules:$NODE_PATH"
for name in browser_boot browser_client browser_scope browser_snapshot browser_timings view_cache map_navigation map_cache map_render_cache map_texture map_survey map_delivery; do
 printf '\n%s\n' "$name"
 node "tests/test_remake_${name}.cjs"
done
python3 -B -m unittest test_remake_engine_batches test_remake_terrain_fields test_remake_diannong test_remake_economic_dependencies test_remake_supply_route_batch test_remake_production_trade test_remake_coastal_passage test_remake_march_supply test_remake_hazard_marches test_remake_relief35 test_remake_battle_grid test_remake_tactical_ai test_remake_tactical_campaign test_remake_browser_runtime test_remake_strategic_ai
node tests/march_wasm_parity.cjs

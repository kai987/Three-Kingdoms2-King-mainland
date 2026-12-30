#!/bin/bash
# Run from the repository root. Check every group even if one fails.
set -eu
export PYTHONDONTWRITEBYTECODE=1 MARCH_CORE_BACKEND=python
export PYTHONPATH=source:tests:tools/economy-balance
output=build/works2/check
mkdir -p "$output"
python3 game/build_history_arc.py --check
python3 game/build_message_locales.py --check
for suite in loading_cover events dialogue strategy order_confirm map_military; do
    node "tests/test_remake_$suite.cjs" >"$output/$suite.log" 2>&1 || { cat "$output/$suite.log"; exit 1; }
done
run_group(){
    local name=$1
    shift
    python3 -m unittest "$@" >"$output/$name.log" 2>&1
}
run_group chronology test_remake_{public_works,historical_campaigns,events,canals,web_build.EventSceneStaticBoundaries,browser_runtime,message_locales} &
chronology=$!
run_group supply test_remake_{city_development,terrain_fields,grain_flow,strategic_granary,grain_economy,food,city_revenue} &
supply=$!
run_group transport test_remake_{transport_capacity,public_granary,industry,map_military,strategy,ai_council,tax_service} &
transport=$!
run_group hazards test_remake_{linked_weather,regional_hazards,island_weather,winter_weather,facilities,battle_command,battle_siege,battle_grid} &
hazards=$!
status=0
for job in "$chronology" "$supply" "$transport" "$hazards"; do
    wait "$job" || status=1
done
tail -n 5 "$output"/*.log
exit "$status"

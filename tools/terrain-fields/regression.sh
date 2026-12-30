#!/bin/bash
# Run at the repository root, after the normal project Python/Node setup.
set -eo pipefail
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export PYTHONPATH="source:build/m410/packages:build/m411/packages:tests${PYTHONPATH:+:$PYTHONPATH}"
export NODE_PATH="$PWD/build/m325/node_modules${NODE_PATH:+:$NODE_PATH}"
d=docs/verification/terrain-fields
b=build/terrain-fields
mkdir -p "$b"
case "$1" in
  prior) set -- test_remake_city_development test_remake_officers test_remake_facilities test_remake_treasures test_remake_treasure_transport test_remake_economy_v2 test_remake_grain_economy test_remake_economy_supply_events test_remake_treasury_campaign ;;
  road) set -- test_remake_march_supply test_remake_survey_march test_remake_march_preview test_remake_march_save_compat test_remake_hazard_marches test_remake_plateau_march test_remake_logistics test_remake_logistics_v2 ;;
  extra) set -- test_remake_industry test_remake_mining test_remake_production_trade test_remake_winter_agriculture ;;
  ai) set -- test_remake_strategic_ai test_remake_ai_deployment ;;
  returns) set -- test_remake_battle_supply test_remake_garrison_postings test_remake_diplomacy test_remake_officer_relations test_remake_han_court test_remake_convoy_rescue ;;
  focus) set -- test_remake_terrain_fields ;;
  web)
    for t in events treasury treasure_transport_ui development_supply_ui facilities economy_supply_events march_supply civil_staff order_confirm; do
      node "tests/test_remake_$t.cjs"
    done
    exit ;;
  browser)
    python3 game/build_web.py --output "$b/site" | python3 -c 'import sys,os; print(sys.stdin.read().replace(os.getcwd()+"/",""),end="")' > "$d/build.txt"
    python3 -m http.server 8969 --bind 127.0.0.1 --directory "$b/site" >"$b/server.log" 2>&1 &
    server=$!
    trap 'kill "$server"' EXIT
    PUNJAB_URL=http://127.0.0.1:8969/ node tools/terrain-fields/browser.cjs >"$d/browser.txt"
    exit ;;
  *) echo 'Choose prior, road, extra, ai, returns, focus, web or browser' >&2; exit 2 ;;
esac
python3 -m unittest "$@"

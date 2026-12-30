#!/bin/bash
# Start at the repo root. Recompute separately from the archived ledgers.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=source:tests:tools/economy-balance PYTHONHASHSEED=0
R=docs/verification/granary-resilience
T=tools/granary-resilience
B=build/granary-resilience
export GRANARY_OUTPUT="$B/replication"
mkdir -p "$GRANARY_OUTPUT"
PYTHONPATH=tools/ci:source python3 -c 'from run_campaign_tests import load_registry; load_registry()'
python3 -m unittest -v test_remake_granary_resilience
python3 -m unittest -v test_remake_{han_autonomy,historic_roads,seasonal_pay}
python3 -m unittest -v test_remake_{public_granary,facilities,facility_campaign,disaster_response,food,industry,historical_disasters,linked_weather,quake_losses,regional_hazards,seismic_damage,seismic_recovery,refugees,regional_market,road_disasters,strategic_granary_v3021}
python3 -m unittest -v test_remake_{message_locales,locales,strategic_ai,disaster_costs,coastal_passage}
for f in facilities dialogue order_confirm capacity_ui i18n_runtime i18n_batches map_disasters; do
  node "tests/test_remake_$f.cjs"
done
python3 "$T/openings.py"
python3 "$T/observe.py"
python3 "$T/year.py"
python3 "$T/condition.py"
python3 "$T/report.py" | diff - "$R/summary.csv"
for raw in observed cycle condition openings; do
  diff "$R/$raw.json" "$GRANARY_OUTPUT/$raw.json"
done
python3 -B game/build_web.py --output "$B/web"
python3 -m http.server 18867 --bind 127.0.0.1 --directory "$B/web" >"$B/static.log" 2>&1 &
server=$!
trap 'kill "$server"' EXIT
sleep 1
kill -0 "$server"
node "$T/ui.cjs" http://127.0.0.1:18867/ "$B/static-probe"

#!/bin/bash
set -euo pipefail
export PYTHONPATH="source:tests${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 MARCH_CORE_BACKEND=rust
python3 -m unittest test_remake_winter_forecast test_remake_winter_supply test_remake_winter_transport \
  test_remake_winter_weather test_remake_grain_economy test_remake_grain_recovery test_remake_winter_agriculture \
  test_remake_strategic_ai test_remake_supply_route_batch test_remake_browser_runtime \
  test_remake_logistics test_remake_treasures test_remake_relief35
bash tools/map-545/check.sh
node --check game/browser-engine-worker.js

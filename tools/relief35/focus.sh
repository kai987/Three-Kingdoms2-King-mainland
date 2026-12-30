#!/bin/bash
set -euo pipefail
export PYTHONPATH=source:tests:tools/economy-balance PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
python3 -B -m unittest -v test_remake_{relief35,seasonal_pay,grain_security,reserves,strategic_ai,diplomacy,ai_council,garrison_postings,supply_route_batch,route_hazards,route_transit,grain_rotation}

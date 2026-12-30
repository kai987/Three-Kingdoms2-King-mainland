#!/bin/bash
set -euo pipefail
export PYTHONPATH=source:tests:tools/economy-balance PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
python3 -B -m unittest -v test_remake_{seasonal_pay,civic,ten_day_calendar,treasures,battle_grid,logistics,domestic,faction_domestic,strategic_ai,public_granary,transport_coordination,winter_transport,allied_travel,hazard_marches,march_core,historic_roads,survey_march,households,family_ai,family_ages,family_changes,clerk_pool,officer_bonds}

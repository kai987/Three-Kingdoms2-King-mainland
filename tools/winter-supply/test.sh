#!/bin/sh
set -eu
sh tools/payroll-defense/test.sh
python3 -m unittest -v test_remake_ai_council test_remake_ten_day_calendar \
  test_remake_battle_supply test_remake_public_granary test_remake_winter_supply
python3 -m unittest -v test_remake_treasures test_remake_battle_grid test_remake_logistics
python3 -m unittest -v test_remake_disaster_response test_remake_economic_dependencies
python3 -m unittest -v test_remake_equipment test_remake_equipment_campaign

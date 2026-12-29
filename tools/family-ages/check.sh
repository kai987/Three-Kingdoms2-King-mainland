#!/bin/sh
# Run from the repository root. Python dependencies follow docs/testing.md.
set -eu
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export PYTHONPATH="source:tests:${PYTHONPATH:-}"
mkdir -p build/ages25
python3 -m unittest -v test_remake_family_ages test_remake_households test_remake_operations \
  test_remake_civil_staff test_remake_generated_officers test_remake_ci_shards
python3 -m unittest -v test_remake_civil_staff_campaign test_remake_historical_succession \
  test_remake_view_transport test_remake_preview_transport test_remake_session_cache test_remake_save_transfer
for name in civil_staff library_status officer_choices officer_controls officer_selection order_confirm placement_ui strategy
do
  node "tests/test_remake_$name.cjs"
done
python3 game/build_campaigns.py --check
python3 tools/family-ages/probe.py >build/ages25/results.jsonl
python3 tools/family-ages/fixture.py
python3 game/build_web.py --output build/ages25/site
python3 -m http.server 8976 --bind 127.0.0.1 --directory build/ages25/site >build/ages25/server.log 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
node tools/family-ages/browser.cjs
python3 tools/family-ages/verify.py build/ages25

#!/bin/bash
# Run from this commit with the native march core, browser and GIS dependencies installed.
# The two historical suites keep their original assertions. Return failure if they do.
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
export PYTHONPATH="$PWD/tests:$PYTHONPATH" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 RAYON_NUM_THREADS=1
b=build/m555
d=docs/verification/map-555
t=tools/map-555
mkdir -p "$b"
run(){ nice -n 15 "$@"; }
run shasum -a256 -c "$d/inputs.sha256" >"$b/input-check.log"
run shasum -a256 -c "$d/SHA256SUMS" >"$b/output-check.log"
run python3 "$t/compile.py" --check
run python3 "$t/audit.py"
for name in calendar openings; do cmp "$b/$name.tsv" "$d/$name.tsv"; done
run python3 tools/map-554/verify.py --installed
run bash tools/map-545/check.sh
for part in 1 2 3 4 5 6; do
    run python3 tools/ci/run_campaign_tests.py --shard "$part" --shards 6 --list-only
done >"$b/scope.json"
focused=(test_remake_coastal_ice test_remake_winter_weather test_remake_winter_forecast test_remake_winter_transport test_remake_winter_agriculture test_remake_maritime test_remake_world_climate test_remake_regional_market test_remake_march_preview test_remake_march_supply test_remake_hazard_marches test_remake_transport_capacity test_remake_transport_emergency test_remake_transport_infrastructure test_remake_preview_transport test_remake_view_transport)
run python3 -m unittest "${focused[@]}"
run python3 -m unittest test_remake_coastal_passage test_remake_regional_hazards test_remake_world_campaign test_remake_allied_travel test_remake_web_build.WebBuildBoundaries.test_gis_cache_key_tracks_world_tiles_and_forts test_remake_web_build.WebBuildBoundaries.test_season_layers_publish_static_assets_and_refuse_stale_art
base=dc897f77e1ab01bc63561a42259faaf7fbc62c73
control=$(mktemp -d "$b/control.XXXXXX")
trap 'rm -rf "$control"' EXIT
git archive "$base" source/remake tests/test_remake_{march_save_compat,march_core,transport_safety}.py tests/campaign_fixtures.py | tar -xf - -C "$control"
mkdir -p "$control/build"
for dir in game build/march-core tests/fixtures; do ln -s "$PWD/$dir" "$control/$dir"; done
control_path="$PWD/$control/source:$PWD/$control/tests:$PYTHONPATH"
PYTHONPATH="$control_path" run python3 "$t/paired.py" "$control" >"$b/before.tsv"
run python3 "$t/paired.py" . >"$b/after.tsv"
cmp "$b/before.tsv" "$b/after.tsv"
cmp "$b/after.tsv" "$d/after.tsv"
status=0
PYTHONPATH="$control_path" run python3 -m unittest test_remake_march_save_compat \
  test_remake_transport_safety.RoadSafetyTests.test_archived_safe_receipt_boundaries_through_real_observer_commands \
  >"$b/control.log" 2>&1 || status=$?
run python3 -m unittest test_remake_march_save_compat test_remake_transport_safety >"$b/units.log" 2>&1 || status=$?
for file in control units; do tail -3 "$b/$file.log"; done
run python3 -I -S -B game/build_web.py --output "$b/web"
run python3 tools/map-554/manifest.py --bundle "$b/web"
run python3 "$t/verify.py"
cmp "$b/historical.tsv" "$d/historical.tsv"
# Supply the URL of a separate local game server, with no unsaved session on it.
if [[ -n "${1:-}" ]]; then
    run node "$t/browser.cjs" "$1"
else
    echo 'Browser not run. Pass a dedicated game URL including #map5=liaobay.' >&2
    exit 2
fi
exit "$status"

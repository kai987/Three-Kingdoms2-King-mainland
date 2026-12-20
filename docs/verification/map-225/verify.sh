#!/bin/sh
# Execute at the repository root with the project's normal Python and Node prerequisites.
set -eu
export PYTHONPATH=source:game:tests NODE_PATH="$PWD/tools/browser-tests/node_modules"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 CARGO_BUILD_JOBS=1
out=build/governance
mkdir -p "$out"
dir=docs/verification/map-225
python3 -B game/build_world_chart.py --check
python3 -B game/build_campaigns.py --check
for shard in 1 2 3 4 5 6;do
    python3 -B tools/ci/run_campaign_tests.py --shard "$shard" --shards 6 --list-only
done >"$out/shards.jsonl"
python3 -B -m unittest test_remake_ci_shards
python3 -B "$dir/check.py" >"$out/scenarios.jsonl"
python3 -B "$dir/observe.py" >"$out/observer.txt"
wc -l "$out/scenarios.jsonl" "$out/observer.txt"
for t in browser_scope map_render_cache world_chart map_history map_geography map_extent map_boundaries map_bridges road_paths map_navigation preview_factions;do
    node "tests/test_remake_$t.cjs"
done
python3 -B -m unittest -v test_remake_world_campaign test_remake_strategy_lab test_remake_refugees \
    test_remake_session_cache test_remake_browser_runtime test_remake_view_transport test_remake_http_server \
    test_remake_message_locales.MessageLocaleTests.test_all_runtime_game_errors_have_a_japanese_translation
if test -e "$dir/scenarios.jsonl";then
    cmp "$dir/scenarios.jsonl" "$out/scenarios.jsonl"
    cmp "$dir/observer.txt" "$out/observer.txt"
fi

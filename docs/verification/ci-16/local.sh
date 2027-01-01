#!/bin/bash
set -eu
export PYTHONPATH=source:tests:tools/ci
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
node --test tests/test_remake_browser_{scope,timings,snapshot}.cjs
for p in desktop-chromium touch-chromium;do
 GITHUB_ACTIONS=true node tools/browser-tests/verify-shards.mjs "$p"
 for s in 1 2 3 4 5; do GITHUB_ACTIONS=true node tools/browser-tests/verify-shards.mjs "$p" "$s";done
done
for b in python rust;do
 MARCH_CORE_BACKEND="$b" python3 -B -m unittest -v test_remake_terrain_art test_remake_default_scenario
 MARCH_CORE_BACKEND="$b" python3 -B -m unittest test_remake_ci_{scope,gate,shards,scoped_runner} test_remake_campaign_soak test_remake_browser_runtime.BrowserRuntimeTests.test_process_tuning_keeps_custom_settings_and_collection_modes
done

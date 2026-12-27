#!/bin/bash
set -eu
export PYTHONPATH=source:tests:tools/ci
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
node --test tests/test_remake_browser_{scope,timings,snapshot}.cjs
bash tools/map-545/check.sh
for device in desktop-chromium touch-chromium; do
 GITHUB_ACTIONS=true node tools/browser-tests/verify-shards.mjs "$device"
 for bin in 1 2 3 4 5; do
   GITHUB_ACTIONS=true node tools/browser-tests/verify-shards.mjs "$device" "$bin"
 done
 if node tools/browser-tests/verify-shards.mjs "$device" 6 >/dev/null 2>&1; then exit 1;fi
done
MARCH_CORE_BACKEND=python python3 -B -m unittest test_remake_ci_{scope,gate,shards,scoped_runner} test_remake_route_render_source test_remake_campaign test_remake_portraits.PortraitIntegrityTests test_remake_retainer_portraits
MARCH_CORE_BACKEND=rust python3 -B -m unittest test_remake_campaign test_remake_ci_shards test_remake_portraits
MARCH_CORE_BACKEND=python GITHUB_SHA=$(git rev-parse HEAD) python3 -B game/build_web.py --output build/web
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --grep 'arrival-based deployment|authoritative tactical movement|city-specific battlefield keeps both' --reporter=list
MARCH_CORE_BACKEND=python python3 -B tools/ci/run_campaign_tests.py --shard 2 --shards 6 --workers 2 --timings build/ci13-python2.json

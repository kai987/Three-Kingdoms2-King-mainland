#!/bin/bash
# Run from a clean checkout with the full project history.
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=docs/verification/map-502
s=build/m502
t=tools/map-502
mkdir -p "$s" build/court-rulers
shasum -a 256 -c "$v/SHA256SUMS"
if ! shasum -a 256 -c "$v/inputs.sha256" >/dev/null 2>&1; then
    upstream="$PWD/$s/previous-501"
    git worktree add --detach "$upstream" 52e0de4ca51ae61fa7fcf17bff8ca89bc13c6374
    (cd "$upstream" && docs/verification/map-501/replay.sh)
    for i in {410..426} 500 50w; do
        mkdir -p "build/m$i"
        cp -R "$upstream/build/m$i/." "build/m$i/"
    done
fi
shasum -a 256 -c "$v/inputs.sha256"
source "$t/env.sh"
if ! node -e "if(require('sharp').versions.sharp!=='0.35.6')process.exit(1)" 2>/dev/null; then
    npm install --prefix build/m426 --no-save sharp@0.35.6
fi
node tools/court-rulers/build.cjs --cover 210-11
shasum -a 256 -c "$v/art.sha256"
"$t/sync.sh"
shasum -a 256 -c "$v/outputs.sha256"
for f in world-audit.json national-audit.json build.txt verify.txt; do diff -u "$v/$f" "$s/$f"; done
for suite in capacity_ui loading_cover i18n_runtime; do node "tests/test_remake_$suite.cjs"; done
python3 -B -m unittest tests.test_remake_web_build.EventSceneStaticBoundaries.test_historical_covers_have_distinct_previews_and_4k_art_at_both_entry_points tests.test_remake_web_build.EventSceneStaticBoundaries.test_history_chapter_entries_match_the_rules_and_scene_allowlist
tools/map-500-world/test.sh
if [[ ! -d tools/web-runtime/node_modules ]]; then npm ci --prefix tools/web-runtime --ignore-scripts; fi
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
python3 -B game/build_web.py --output "$s/site"
export GAME_PORT=18997 GIS_PORT=18998
TK2_STATIC_TEST_PORT=$GAME_PORT node tests/browser_static_server.mjs "$s/site" >"$s/game.log" 2>&1 &
app=$!
PORT=$GIS_PORT node tools/map-416/serve.cjs >"$s/atlas.log" 2>&1 &
atlas=$!
trap 'kill "$app" "$atlas" 2>/dev/null || :' EXIT
sleep 1
kill -0 "$app" "$atlas"
node "$t/menu.cjs"
node "$t/gis.cjs"
node tools/court-rulers/browser.cjs "http://127.0.0.1:$GAME_PORT/Three-Kingdoms2-King-mainland/"

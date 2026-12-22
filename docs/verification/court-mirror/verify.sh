#!/bin/sh
# Run from the repository root with the browser-test dependencies installed.
set -eu
export PYTHONPATH=source:tests
dir=docs/verification/court-mirror
cli=tools/browser-tests/node_modules/@playwright/test/cli.js
node "$dir/geometry.cjs"
python3 -B game/build_web.py --output build/web
node "$dir/geometry.cjs" build/web
for s in loading_cover preview_factions capacity_ui; do
 node "tests/test_remake_$s.cjs"
done
python3 -B -m unittest test_remake_web_build.EventSceneStaticBoundaries \
 test_remake_web_build.WebBuildBoundaries.test_local_script_and_stylesheet_versions_hash_the_published_contents
for suite in court-mirror court-alignment ui-2.0 court-menu-v2 court-menu court-controls; do
 node "$cli" test --config "docs/verification/$suite/playwright.config.mjs" --workers=2
done
node "$cli" test --config tools/browser-tests/playwright.config.mjs --workers=1 \
 --project=desktop-chromium --reporter=list -g "Map 2.0 switches live topics"

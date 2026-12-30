#!/bin/bash
# Clean checkout with the project Chromium/runtime dependencies installed.
set -euo pipefail
b=build/m325
d=docs/verification/map-325
rev=f451930275a5f6389f692854f5fc1bac642703d0
mkdir -p "$b" build/m315/public
shasum -a 256 -c "$d/SHA256SUMS" docs/verification/court-reading/inputs.sha256
npm install --prefix "$b" --no-save sharp@0.35.6
export NODE_PATH="$PWD/$b/node_modules:$PWD/tools/browser-tests/node_modules"
export PYTHONPATH="tools/court-seal:source:game:tests"
git show "$rev:game/assets/court-inscription.woff" > "$b/original.woff"
cp "$b/original.woff" game/assets/court-inscription.woff
node tools/court-seal/menu-chars.cjs > "$b/chars.txt"
python3 -B tools/court-seal/menu.py "$b/chars.txt" build/ui44/delivery/TW-Kai.ttf build/ui31/fonts/YujiSyuku-Regular.ttf
python3 -B docs/verification/court-d/check.py
python3 -B docs/verification/court-reading/check.py build/ui44/delivery/TW-Kai.ttf
python3 -B "$d/weights.py" "$b/original.woff" | cmp - "$d/weights.json"
node game/render_estuaries.cjs | cmp - "$d/seams.txt"
node "$d/water.cjs" | cmp - "$d/mask.jsonl"
shasum -a 256 -c "$d/SHA256SUMS"
sed '$d' docs/verification/map-320/check.sh | bash -e
python3 -B -m unittest test_remake_web_build test_remake_map_presentation test_remake_canals test_remake_locales test_remake_message_locales
python3 -B game/build_web.py
cli=tools/browser-tests/node_modules/@playwright/test/cli.js
node "$cli" test --config docs/verification/court-d/playwright.config.mjs --workers=2 --reporter=list
node "$cli" test --config tools/browser-tests/playwright.config.mjs --workers=2 --reporter=list -g 'city road beds|map mouse/touch pan'
if [[ ! -d "$b/previous" ]]; then
 git worktree add --detach "$b/previous" "$rev"
 (cd "$b/previous" && npm ci --prefix tools/web-runtime --ignore-scripts && python3 -B game/build_web.py)
fi
test "$(git -C "$b/previous" rev-parse HEAD)" = "$rev"
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs "$b/previous/build/web" &
base=$!
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
site=$!
python3 -m http.server 8956 --bind 127.0.0.1 --directory build/m315/public &
gallery=$!
trap 'kill "$gallery" "$site" "$base" 2>/dev/null || true' EXIT
sleep 1
BASE_PORT=8951 node "$d/live.cjs" --base
node "$d/live.cjs"
node "$d/view.cjs"
REVIEW_GROUP=../m325/verified node docs/verification/map-320/scan.cjs current
sed -n 's|build/m324/confirmed/|build/m325/verified/|p' docs/verification/map-324/local.sha256 | shasum -a 256 -c -
test "$(find "$b/verified" -name '*.json' | wc -l | tr -d ' ')" = 90

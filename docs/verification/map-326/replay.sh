#!/bin/bash
set -euo pipefail
b=build/m326
d=docs/verification/map-326
rev=145fae4396aa428a1e5766cb99113f6ef6ec4fd8
mkdir -p "$b" build/m315/public
shasum -a 256 -c "$d/SHA256SUMS" "$d/inputs.sha256"
npm install --prefix "$b" --no-save sharp@0.35.6
export NODE_PATH="$PWD/$b/node_modules:$PWD/tools/browser-tests/node_modules"
export PYTHONPATH="source:game:tests"
python3 -B game/build_harbours.py "$b" --check
node "$d/audit.cjs"
cmp "$d/routes.tsv" "$b/routes.tsv"
cmp "$d/lanes.tsv" "$b/lanes.tsv"
sed '$d' docs/verification/map-320/check.sh | bash -e
python3 -B -m unittest test_remake_web_build test_remake_map_presentation test_remake_canals test_remake_world_campaign test_remake_coastal_passage test_remake_transport_infrastructure test_remake_march_preview
python3 -B game/build_web.py
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=2 --reporter=list -g 'wharf facilities|city road beds|map mouse/touch pan|Map 2.3 grain|map march preview shows|World campaign toggles'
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
TEST_BOARD_PORT=8951 REVIEW_GROUP=../m326/reference node docs/verification/map-320/scan.cjs current
REFERENCE="$b/reference" node "$d/boards.cjs" | tee "$b/boards.txt"
cmp "$b/boards.txt" "$d/boards.txt"

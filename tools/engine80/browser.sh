#!/usr/bin/env bash
set -eu
B=build/engine80
T=tools/engine80
V=${ENGINE_EVIDENCE:-docs/verification/engine80}
python3 -m http.server 19189 --bind 127.0.0.1 -d "$B/pair" >$B/paired.log 2>&1 & worker=$!
TK2_STATIC_TEST_PORT=19186 node tests/browser_static_server.mjs "$B/pair/control" >$B/oldstatic.log 2>&1 & old=$!
TK2_STATIC_TEST_PORT=19187 node tests/browser_static_server.mjs "$B/pair/new" >$B/newstatic.log 2>&1 & new=$!
trap 'kill "$worker" "$old" "$new"' EXIT
mkdir -p "$V/fallback"
for mode in desktop touch iphone; do
 for turn in 99 180; do
  node "$T/web.cjs" "$mode" "$turn" "$V"
 done
done
BLOCK_HELPER=1 node "$T/web.cjs" desktop 99 "$V/fallback" new 2
node tools/gl61/map.cjs "$V/map.json" http://127.0.0.1:19189/new/ http://127.0.0.1:19189/control/
node tools/cdn72/cold.cjs "$V/start.json" 19186 19187
node tools/fast62/restore.cjs "$V/restore.json" http://127.0.0.1:19189/new/
# Keep the unmodified development-server scene suite separate from the
# service-worker trace. Count actual HTTP requests for the static site.
node tools/gl61/scenes.cjs local "$V/scenes.json"
bash tools/engine80/atlas.sh

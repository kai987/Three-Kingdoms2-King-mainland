#!/usr/bin/env bash
set -eu
B=build/engine81
T=tools/engine81
V=${ENGINE_EVIDENCE:-docs/verification/engine81}
python3 -m http.server 19189 --bind 127.0.0.1 -d "$B/pair" >$B/paired.log 2>&1 & worker=$!
trap 'kill "$worker"' EXIT
mkdir -p "$V/fallback"
for mode in desktop touch iphone; do
 for turn in 99 180; do
  node "$T/web.cjs" "$mode" "$turn" "$V"
 done
done
BLOCK_HELPER=1 node "$T/web.cjs" desktop 99 "$V/fallback" new 2
node tools/gl61/map.cjs "$V/map.json" http://127.0.0.1:19189/new/ http://127.0.0.1:19189/control/

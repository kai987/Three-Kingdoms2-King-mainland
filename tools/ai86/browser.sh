#!/usr/bin/env bash
set -eu
V=${ENGINE_EVIDENCE:-docs/verification/ai86}
B=build/ai86
python3 -m http.server 19189 --bind 127.0.0.1 -d "$B/pair" > "$B/web-$1.log" 2>&1 & server=$!
trap 'kill "$server"' EXIT
sleep 1
kill -0 "$server"
mkdir -p "$V/fallback"
for mode in desktop touch iphone; do
 for turn in 99 180; do
  node tools/engine81/web.cjs "$mode" "$turn" "$V"
 done
done
BLOCK_HELPER=1 node tools/engine81/web.cjs desktop 99 "$V/fallback" new 2

#!/usr/bin/env bash
set -eu
B=build/engine80
V=${ENGINE_EVIDENCE:-docs/verification/engine80}
python3 -m http.server 19183 --bind 127.0.0.1 -d "$B/pair" >$B/trace-atlas.log 2>&1 & worker=$!
trap 'kill "$worker"' EXIT
node tools/engine80/atlas.cjs "$PWD/$V" 19183
grep -E 'GET /(control|new)/assets/map-426/atlas[124]/(winter/)?expanded' "$B/trace-atlas.log" >"$V/trace-atlas.txt"

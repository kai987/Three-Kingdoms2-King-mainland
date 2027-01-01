#!/usr/bin/env bash
set -eu
B=build/engine80
python3 -m http.server 19189 --bind 127.0.0.1 -d "$B/pair" >$B/recheck-server.log 2>&1 & worker=$!
trap 'kill "$worker"' EXIT
node tools/gl61/scenes.cjs http://127.0.0.1:19189/new/ "${ENGINE_EVIDENCE:-docs/verification/engine80}/scenes.json"

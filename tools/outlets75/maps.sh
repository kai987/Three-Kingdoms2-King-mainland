#!/usr/bin/env bash
set -eu
port=${1:-19078}
out=build/outlets75
python3 tools/bohai66/bundle.py "$out/site"
python3 -m http.server "$port" --bind 127.0.0.1 --directory "$out/site" > "$out/site-server.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for retry in {1..40}; do
  kill -0 "$pid" || exit 1
  if curl -sfo /dev/null "http://127.0.0.1:$port/"; then break; fi
  sleep 1
done
for region in full core; do
  node tools/bohai66/views.cjs "http://127.0.0.1:$port/" outlets "$out/shots-$region" "$region"
done

#!/bin/bash
set -eu
mkdir -p build/trade63
python3 -I -S -B game/serve.py --port 18973 >build/trade63/server.log 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
curl -fsS --retry 35 --retry-delay 1 --retry-connrefused http://127.0.0.1:18973/ -o /dev/null
node tools/trade63/ui.cjs http://127.0.0.1:18973/

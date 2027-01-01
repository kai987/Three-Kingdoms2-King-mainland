#!/usr/bin/env bash
set -eu
port=${1:-19077}
out=build/outlets75
mkdir -p "$out"
python3 -B game/serve.py --port "$port" > "$out/server.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for retry in {1..40}; do
  kill -0 "$pid" || exit 1
  if curl -sfo /dev/null "http://127.0.0.1:$port/"; then break; fi
  sleep 1
done
node tools/outlets75/ui.cjs "$port"

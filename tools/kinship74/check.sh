#!/usr/bin/env bash
set -eu
stage=$1
port=$2
out=build/kinship74
mkdir -p "$out"
python3 -B game/serve.py --port "$port" > "$out/$stage-server.log" 2>&1 &
pid=$!
trap 'kill $pid 2>/dev/null || true' EXIT
for retry in {1..40}; do
  kill -0 "$pid" || exit 1
  if curl -sfo /dev/null "http://127.0.0.1:$port/"; then break; fi
  sleep 1
done
node tools/kinship74/ui.cjs "$port" "$stage" > "$out/$stage-ui.jsonl"

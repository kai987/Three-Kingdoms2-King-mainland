#!/bin/sh
set -eu
mkdir -p build/kin53
python3 tools/kin53/observer.py
for skin in court oil; do
  port=18948
  if [ "$skin" = oil ]; then port=18949; fi
  python3 -I -S -B game/serve.py --port "$port" > "build/kin53/$skin.log" 2>&1 &
  server=$!
  trap 'kill "$server" 2>/dev/null || true' EXIT
  curl --silent --retry 25 --retry-delay 1 --retry-connrefused "http://127.0.0.1:$port/" -o /dev/null
  kill -0 "$server"
  node tools/kin53/ui.cjs "$port" "$skin"
  kill "$server"
  wait "$server" || true
  trap - EXIT
done

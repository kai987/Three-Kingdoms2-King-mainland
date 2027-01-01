#!/usr/bin/env bash
# Run from the repo root with the private, unmodified input as the sole argument.
set -euo pipefail
source tools/map-502/env.sh
export PYTHONPATH="$PWD/tests:$PWD/tools/shore:$PWD/tools/river-oil:$PWD/tools/map-558:$PYTHONPATH"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
out=build/relief76
mkdir -p "$out"
python3 -m unittest test_remake_disaster_response test_remake_disaster_costs test_remake_command_books \
  test_remake_command_books_services test_remake_browser_runtime test_remake_view_transport \
  test_remake_save_transfer test_remake_coastal_passage
for suite in browser_client command_books order_confirm save_transfer; do
  node "tests/test_remake_$suite.cjs"
done
python3 -I -S -B game/build_web.py --output "$out/site"
if [[ $# == 0 ]]; then exit 0; fi
for backend in rust python; do
  MARCH_CORE_BACKEND="$backend" python3 tools/relief76/replay.py "$1" "$out/continuation-$backend.tk2.json" | tee "$out/$backend.txt"
done
diff <(grep '^canonical state' "$out/rust.txt") <(grep '^canonical state' "$out/python.txt")
python3 - <<'PY'
from test_remake_disaster_response import opening
import json
from pathlib import Path
Path('build/relief76/ma.json').write_text(json.dumps(opening().session.export_save(compact=True),ensure_ascii=False,separators=(',',':')))
PY
for port in 19080 19081; do
  (
    if [[ $port == 19080 ]]; then
      python3 -B game/serve.py --port "$port" > "$out/$port.log" 2>&1 &
    else
      python3 -m http.server "$port" --bind 127.0.0.1 --directory "$out/site" > "$out/$port.log" 2>&1 &
    fi
    pid=$!
    trap 'kill "$pid" 2>/dev/null || true' EXIT
    for retry in {1..40}; do
      kill -0 "$pid"
      if curl -sfo /dev/null "http://127.0.0.1:$port/"; then break; fi
      sleep 1
    done
    kill -0 "$pid"
    for mode in normal before after; do
      width=1440
      if [[ $mode == after ]]; then width=390; fi
      node tools/relief76/ui.cjs "$port" "$1" "$mode" "$width"
    done
    if [[ $port == 19081 ]]; then
      node tools/relief76/ui.cjs "$port" "$out/continuation-rust.tk2.json" copy 390
      node tools/relief76/ui.cjs "$port" "$out/ma.json" budget 1440
    fi
  )
done

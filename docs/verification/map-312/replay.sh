#!/bin/bash
# Run from a checkout of Map 3.12 with web, Python and Playwright dependencies installed.
set -euo pipefail
d=docs/verification/map-312
b=build/m312
public=build/road-study-5ccedb40/public
mkdir -p "$b" build/m311 "$public"
shasum -a 256 -c "$d/SHA256SUMS" "$d/geometry.sha256"
function prepare_control() {
  local folder="$1" rev="$2" f
  if [[ ! -d "$folder/base" ]]; then
    if [[ ! -d "$folder/base-tree" ]]; then
      git worktree add --detach "$folder/base-tree" "$rev"
    fi
    (cd "$folder/base-tree" && npm ci --prefix tools/web-runtime --ignore-scripts && python3 -B game/build_web.py)
    cp -R "$folder/base-tree/build/web" "$folder/base"
  fi
  for f in app.js map-landscape.js map-extent.js project-map.js; do
    git show "$rev:game/$f" | cmp - "$folder/base/$f"
  done
}
prepare_control build/m311 65307c4dd52d9595ad5ff264dadac0a8affe61e6
prepare_control "$b" 8e444a5ecc9d2e1ea1278c99fb60382ea72656e0
python3 -B game/build_road_field.py --check
python3 -B game/build_web.py
bash "$d/check.sh"
bash "$d/browser.sh"

for port in 8952 8951 8947 8956; do
  if curl -s --max-time 2 "http://127.0.0.1:$port/" >/dev/null; then
    echo "Port $port is occupied" >&2
    exit 1
  fi
done
TK2_STATIC_TEST_PORT=8952 node tests/browser_static_server.mjs build/m311/base &
raw=$!
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs "$b/base" &
control=$!
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
current=$!
python3 -m http.server 8956 --bind 127.0.0.1 --directory "$public" &
gallery=$!
trap 'kill "$raw" "$control" "$current" "$gallery" 2>/dev/null || true' EXIT
for side in raw base current; do
  node "$d/scan.cjs" "$side"
done
node "$d/live.cjs" --base
node "$d/live.cjs"
node "$d/survey.cjs" >"$b/scenes.txt"
node "$d/banks.cjs" >"$b/banks.log"
python3 -B "$d/measure.py" >"$b/measure.json"
python3 -B "$d/compare.py" >"$b/verified.json"
for file in scenes.txt measure.json verified.json; do
  cmp "$b/$file" "$d/$file"
done
cmp "$b/banks.log" "$d/banks.txt"
grep '\.json$' "$d/local.sha256" | shasum -a 256 -c -
node "$d/view.cjs"

#!/bin/bash
# Run in a clean checkout of the submitted revision with browser-test and web dependencies.
set -euo pipefail
d=docs/verification/map-315
b=build/m315
rev=188293ace58f7d91dfd4476426253c24902cc6eb
export NODE_PATH="$PWD/tools/browser-tests/node_modules"
mkdir -p "$b/native" "$b/public"
shasum -a 256 -c "$d/SHA256SUMS" "$d/inputs.sha256" "$d/tiles.sha256"
for port in 8951 8947 8956 18917; do
  if curl -s --max-time 2 "http://127.0.0.1:$port/" >/dev/null; then
    echo "Port $port is occupied" >&2
    exit 1
  fi
done
if [[ ! -d "$b/base-tree" ]]; then
  git worktree add --detach "$b/base-tree" "$rev"
fi
test "$(git -C "$b/base-tree" rev-parse HEAD)" = "$rev"
git -C "$b/base-tree" diff --exit-code HEAD -- game source
(cd "$b/base-tree" && npm ci --prefix tools/web-runtime --ignore-scripts && python3 -B game/build_web.py)
control_dir="$b/base-tree/build/web"
for x in tiles rivers_lake_centerlines.zip land.zip lakes.zip; do
  if [[ ! -e "$b/native/$x" && -e "build/m38/$x" ]]; then
    ln -s "../../m38/$x" "$b/native/$x"
  fi
done
python3 -B game/build_extent.py "$b/native" --fetch
# Repaint only in an isolated checkout. The default measures the signed tiles.
if [[ "${REPAINT:-0}" == 1 ]]; then
  node game/render_extent.cjs "$b/native" --river-proof
  python3 -B game/build_road_field.py
  python3 -B game/build_bridge_banks.py
  node game/render_canals.cjs "$b/native"
  cmp "$b/native/canal-wet.json" "$d/canal-wet.json"
fi
shasum -a 256 -c "$d/SHA256SUMS" "$d/tiles.sha256"
node "$d/atlas.cjs"
for x in places epochs water joins; do cmp "$b/$x.tsv" "$d/$x.tsv"; done
python3 -B game/build_web.py
node tests/test_remake_map_chronology.cjs --bridges > "$b/routes.tsv"
cmp "$b/routes.tsv" "$d/routes.tsv"
bash "$d/check.sh"
bash "$d/browser.sh"
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs "$control_dir" &
control=$!
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
current=$!
python3 -m http.server 8956 --bind 127.0.0.1 --directory "$b/public" &
gallery=$!
trap 'kill "$control" "$current" "$gallery" 2>/dev/null || true' EXIT
node "$d/scan.cjs" base
node "$d/scan.cjs" current
node "$d/live.cjs" --base
node "$d/live.cjs"
node "$d/catalog.cjs"
node "$d/reserve.cjs"
python3 -B "$d/measure.py" > "$b/verified.json"
python3 -B "$d/measure.py" --wide > "$b/wide.txt"
for x in verified.json wide.txt; do cmp "$b/$x" "$d/$x"; done
shasum -a 256 -c "$d/local.sha256"
node "$d/view.cjs"

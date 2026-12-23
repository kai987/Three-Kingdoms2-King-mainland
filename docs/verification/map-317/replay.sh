#!/bin/bash
# Use a separate checkout. The static preview must not overwrite a running test.
set -euo pipefail
d=docs/verification/map-317
prev=docs/verification/map-315
b=build/m317
rev=0e8d62af09e7d559321852173036a826b63d5dd6
export NODE_PATH="$PWD/tools/browser-tests/node_modules"
mkdir -p "$b/native" build/m315/public
shasum -a 256 -c "$d/SHA256SUMS" "$prev/inputs.sha256" "$d/tiles.sha256"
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
(cd "$b/base-tree" && shasum -a 256 -c ../../../docs/verification/map-317/baseline.sha256 &&
  npm ci --prefix tools/web-runtime --ignore-scripts && python3 -B game/build_web.py)
if [[ ! -e "$b/base" ]]; then ln -s base-tree/build/web "$b/base"; fi
test "$b/base" -ef "$b/base-tree/build/web"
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
  shasum -a 256 -c "$d/native.sha256"
  cmp "$b/native/canal-wet.json" "$d/canal-wet.json"
fi
shasum -a 256 -c "$d/SHA256SUMS" "$d/tiles.sha256"
python3 -B game/build_fort_sites.py --check
PYTHONPATH=game python3 -B "$d/water.py" > "$b/water.log"
cmp "$b/water.log" "$d/water-check.txt"
node "$d/atlas.cjs"
node tests/test_remake_map_chronology.cjs --bridges > "$b/routes.tsv"
for f in places epochs routes joins water; do cmp "$b/$f.tsv" "$d/$f.tsv"; done
python3 -B game/build_web.py
bash "$d/check.sh"
bash "$prev/browser.sh"
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs "$b/base-tree/build/web" &
control=$!
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
current=$!
python3 -m http.server 8956 --bind 127.0.0.1 --directory build/m315/public &
gallery=$!
trap 'kill "$control" "$current" "$gallery" 2>/dev/null || true' EXIT
node "$d/scan.cjs" base
node "$d/live.cjs" --base
python3 -B "$d/measure.py" --baseline
cp "$b/results.tsv" "$b/baseline.tsv"
# Optional isolated reproduction of two rejected intermediate surveys.
if [[ "${PILOT:-0}" == 1 ]]; then
  bash "$d/pilot.sh"
fi
node "$d/scan.cjs" current
node "$d/live.cjs"
node "$d/catalog.cjs"
node "$d/reserve.cjs"
python3 -B "$d/measure.py"
python3 -B "$d/audit.py"
python3 -B "$d/bridges.py" > "$b/verified.json"
python3 -B "$d/bridges.py" --confluences > "$b/confluences.tsv"
python3 -B "$d/bridges.py" --wide > "$b/unclear.log"
cmp "$b/unclear.log" "$d/wide.txt"
for f in audit.tsv verified.json confluences.tsv; do cmp "$b/$f" "$d/$f"; done
shasum -a 256 -c "$d/local.sha256"
node "$d/view.cjs"

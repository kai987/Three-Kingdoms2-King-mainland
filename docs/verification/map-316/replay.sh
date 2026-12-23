#!/bin/bash
# Use a separate checkout. The static preview must not overwrite a running test.
set -euo pipefail
d=docs/verification/map-316
prev=docs/verification/map-315
b=build/m316
rev=efe254c839f955785e3a0a76e3d6aa8c0bbb6315
export NODE_PATH="$PWD/tools/browser-tests/node_modules"
mkdir -p "$b" build/m315/public
shasum -a 256 -c "$d/SHA256SUMS" "$prev/inputs.sha256" "$prev/tiles.sha256"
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
(cd "$b/base-tree" && shasum -a 256 -c ../../../docs/verification/map-316/baseline.sha256 &&
  npm ci --prefix tools/web-runtime --ignore-scripts && python3 -B game/build_web.py)
python3 -B game/build_fort_sites.py --check
node "$d/atlas.cjs"
node tests/test_remake_map_chronology.cjs --bridges > "$b/routes.tsv"
for f in places epochs routes; do cmp "$b/$f.tsv" "$d/$f.tsv"; done
python3 -B game/build_web.py
bash "$prev/check.sh"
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
node "$d/scan.cjs" current
node "$d/live.cjs"
node "$d/catalog.cjs"
node "$d/reserve.cjs"
python3 -B "$d/measure.py"
python3 -B "$d/audit.py"
python3 -B "$d/bridges.py" > "$b/verified.json"
for f in audit.tsv verified.json; do cmp "$b/$f" "$d/$f"; done
shasum -a 256 -c "$d/local.sha256"
node "$d/view.cjs"

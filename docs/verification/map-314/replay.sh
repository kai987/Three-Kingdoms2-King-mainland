#!/bin/bash
# From the repository root at Map 3.14. Requires project Python, web and browser test dependencies.
set -euo pipefail
d=docs/verification/map-314
b=build/m314
public=build/road-study-5ccedb40/public
rev=e37b49a5ac142bac425e907fe013e90c81664ea8
mkdir -p "$b" "$public"
shasum -a 256 -c "$d/SHA256SUMS" "$d/geometry.sha256" "$d/tiles.sha256"
for port in 8951 8947 8956 18917; do
  if curl -s --max-time 2 "http://127.0.0.1:$port/" >/dev/null; then
    echo "Port $port is occupied" >&2
    exit 1
  fi
done
if [[ ! -d "$b/base" ]]; then
  if [[ ! -d "$b/base-tree" ]]; then
    git worktree add --detach "$b/base-tree" "$rev"
  fi
  (cd "$b/base-tree" && npm ci --prefix tools/web-runtime --ignore-scripts && python3 -B game/build_web.py)
  cp -R "$b/base-tree/build/web" "$b/base"
fi
for f in app.js court.css map-bridge-fit.js map-landscape.js map-extent.js map-road-fit.js project-map.js; do
  git show "$rev:game/$f" | cmp - "$b/base/$f"
done
python3 -B game/build_web.py
bash "$d/check.sh"
bash "$d/browser.sh"
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs "$b/base" &
control=$!
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
current=$!
python3 -m http.server 8956 --bind 127.0.0.1 --directory "$public" &
gallery=$!
trap 'kill "$control" "$current" "$gallery" 2>/dev/null || true' EXIT
node "$d/scan.cjs" base
mkdir -p "$b/first-scan"
patch -s -o "$b/first-scan/map-bridge-fit.js" game/map-bridge-fit.js < "$d/first-scan.patch"
node "$d/scan.cjs" first
node "$d/scan.cjs" current
node "$d/live.cjs" --base
node "$d/live.cjs"
cmp "$b/before.json" "$b/after.json"
node "$d/live.cjs" --early --base
node "$d/live.cjs" --early
cmp "$b/early-before.json" "$b/early-after.json"
node "$d/catalog.cjs"
node "$d/reserve.cjs"
node "$d/stages.cjs" > "$b/stages.log"
cmp "$b/stages.log" "$d/stages.txt"
python3 -B "$d/measure.py" --first >"$b/first-scan/verified.json"
python3 -B "$d/measure.py" >"$b/verified.json"
cmp "$b/verified.json" "$d/verified.json"
python3 -B "$d/measure.py" --wide > "$b/wide.txt"
cmp "$b/wide.txt" "$d/wide.txt"
python3 -B "$d/summary.py" > "$b/summary.txt"
cmp "$b/summary.txt" "$d/summary.txt"
grep '\.json$' "$d/local.sha256" | shasum -a 256 -c -
node "$d/view.cjs"

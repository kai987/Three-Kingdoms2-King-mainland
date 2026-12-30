#!/bin/bash
# Run from the repository root with the project Python, web runtime and Playwright installed.
set -euo pipefail
b=build/m311
d=docs/verification/map-311
old=65307c4dd52d9595ad5ff264dadac0a8affe61e6
mkdir -p "$b" build/road-study-5ccedb40/public
shasum -a 256 -c "$d/SHA256SUMS" "$d/geometry.sha256"
if [[ ! -d "$b/base" ]]; then
  git worktree add --detach "$b/base-tree" "$old"
  (cd "$b/base-tree" && npm ci --prefix tools/web-runtime --ignore-scripts && python3 -B game/build_web.py)
  cp -R "$b/base-tree/build/web" "$b/base"
fi
for f in app.js map-landscape.js map-extent.js project-map.js; do
  git show "$old:game/$f" | cmp - "$b/base/$f"
done
python3 -B game/build_web.py
python3 -B "$d/routes.py" >"$b/routes.json"
cmp "$b/routes.json" "$d/routes.json"
bash "$d/check.sh"
bash "$d/browser.sh"
# Use three free loopback ports. These servers only run during the comparison.
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs "$b/base" &
control=$!
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
current=$!
python3 -m http.server 8956 --bind 127.0.0.1 --directory build/road-study-5ccedb40/public &
gallery=$!
trap 'kill "$control" "$current" "$gallery" 2>/dev/null || true' EXIT
node "$d/scan.cjs" --base
node "$d/scan.cjs"
node "$d/live.cjs" --base
node "$d/live.cjs"
python3 -B "$d/compare.py" >"$b/verified.json"
cmp "$b/verified.json" "$d/verified.json"
node "$d/view.cjs"

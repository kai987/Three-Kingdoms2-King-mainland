#!/bin/bash
# Run from a fresh checkout with Chromium and the web dependencies installed.
set -euo pipefail
d=docs/verification/map-320
b=build/m320
rev=43a4f017819edcb64070cd342f4c14cc060e3961
mkdir -p "$b" build/m315/public
shasum -a 256 -c "$d/SHA256SUMS" docs/verification/map-315/inputs.sha256 docs/verification/map-320/tiles.sha256
for port in 8951 8947 8956 18917; do
  if curl -s --max-time 2 "http://127.0.0.1:$port/" >/dev/null; then
    echo "Port $port is occupied" >&2
    exit 1
  fi
done
if [[ ! -d "$b/base-tree" ]]; then git worktree add --detach "$b/base-tree" "$rev"; fi
test "$(git -C "$b/base-tree" rev-parse HEAD)" = "$rev"
git -C "$b/base-tree" diff --exit-code HEAD -- game source
(cd "$b/base-tree" && shasum -a 256 -c ../../../docs/verification/map-320/baseline.sha256 &&
 npm ci --prefix tools/web-runtime --ignore-scripts && python3 -B game/build_web.py)
ln -s base-tree/build/web "$b/base"
# Optional repaint from the terrain source, before the survey comparison:
# python3 -B game/build_extent.py "$b/native" --fetch
# node game/render_extent.cjs "$b/native" --river-proof
# node game/render_canals.cjs "$b/native"
python3 -B "$d/coast.py"
git diff --exit-code HEAD -- game/map-source/jinzhou-survey.json
python3 -B game/build_fort_sites.py --check
python3 -B game/build_web.py
bash "$d/check.sh"
bash docs/verification/map-315/browser.sh
# Input to the isolated fitting pass is 3.17 geometry, before 3.18 sharing.
test ! -d "$b/input"
test ! -d "$b/before"
git worktree add --detach "$b/input-tree" 2eb3a0f9b132d86205579f4987ff2b1f4a66539f
(cd "$b/input-tree" && npm ci --prefix tools/web-runtime --ignore-scripts && python3 -B game/build_web.py)
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs "$b/input-tree/build/web" &
old=$!
trap 'kill "$old" 2>/dev/null || true' EXIT
node "$d/scan.cjs" base
mv "$b/before" "$b/input"
kill "$old"
wait "$old" || true
trap - EXIT
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs "$b/base-tree/build/web" &
control=$!
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
current=$!
python3 -m http.server 8956 --bind 127.0.0.1 --directory build/m315/public &
gallery=$!
trap 'kill "$control" "$current" "$gallery" 2>/dev/null || true' EXIT
node "$d/scan.cjs" base
node "$d/live.cjs" --base
node "$d/scan.cjs" current
node "$d/live.cjs"
cmp "$b/before.json" "$b/after.json"
node "$d/catalog.cjs"
node "$d/reserve.cjs"
node tests/test_remake_map_chronology.cjs --bridges > "$b/routes.tsv"
cut -f1-10 docs/verification/map-319/routes.tsv > "$b/old-routes.tsv"
cut -f1-10 "$b/routes.tsv" | cmp - "$b/old-routes.tsv"
node "$d/preview.cjs" accepted
diff -qr "$b/accepted" "$b/current"
python3 -B "$d/compare.py" planned
python3 -B "$d/near.py" current > "$b/near.tsv"
python3 -B "$d/bridges.py" > "$b/verified.json"
python3 -B "$d/bridges.py" --wide > "$b/wide.txt"
python3 -B "$d/bridges.py" --confluences > "$b/confluences.tsv"
python3 -B "$d/audit.py" > "$b/audit.tsv"
node "$d/measure.cjs" current
python3 -B "$d/cities.py" current > "$b/cities.tsv"
for f in audit.tsv planned-comparison.json verified.json routes.tsv near.tsv wide.txt confluences.tsv measure.json wide-forks.tsv cities.tsv; do
  cmp "$b/$f" "$d/$f"
done
shasum -a 256 -c "$d/local.sha256"
node "$d/view.cjs"
if [[ "${PILOT:-0}" == 1 ]]; then
  bash "$d/trials.sh"
fi

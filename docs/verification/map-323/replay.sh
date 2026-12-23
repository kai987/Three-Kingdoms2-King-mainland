#!/bin/bash
# From a clean checkout. Requirements and runtime ports match Map 3.20.
set -euo pipefail
d=docs/verification/map-323
old=docs/verification/map-320
b=build/m323
rev=43da244efeaaadbaac9d08bcb92c3b125453e688
shasum -a 256 -c "$d/SHA256SUMS"
mkdir -p "$b" build/m315/public
if [[ ! -d build/m322/confirmed ]]; then
  git worktree add --detach "$b/previous" "$rev"
  (cd "$b/previous" && npm ci --prefix tools/web-runtime --ignore-scripts &&
    npm ci --prefix tools/browser-tests --ignore-scripts && bash docs/verification/map-322/replay.sh)
  ln -s m323/previous/build/m322 build/m322
  if [[ ! -d build/m320 ]]; then ln -s m323/previous/build/m320 build/m320; fi
fi
shasum -a 256 -c "$old/local.sha256" docs/verification/map-322/local.sha256
if [[ ! -d "$b/previous" ]]; then
  git worktree add --detach "$b/previous" "$rev"
  (cd "$b/previous" && npm ci --prefix tools/web-runtime --ignore-scripts && python3 -B game/build_web.py)
fi
test "$(git -C "$b/previous" rev-parse HEAD)" = "$rev"
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs "$b/previous/build/web" &
base=$!
trap 'kill "$base" 2>/dev/null || true' EXIT
python3 -B game/build_web.py
bash "$old/check.sh"
bash docs/verification/map-315/browser.sh
BASE_PORT=8951 node "$d/live.cjs" --base
kill "$base"
trap - EXIT
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
site=$!
python3 -m http.server 8956 --bind 127.0.0.1 --directory build/m315/public &
gallery=$!
trap 'kill "$site" "$gallery" 2>/dev/null || true' EXIT
REVIEW_GROUP=../m323/confirmed node "$old/scan.cjs" current
node "$d/live.cjs"
cmp "$b/before.json" "$b/after.json"
node "$d/preview.cjs" accepted
diff -qr "$b/accepted" "$b/confirmed"
node "$d/measure.cjs" confirmed
python3 -B "$d/route.py" confirmed > "$b/route.tsv"
node "$d/bends.cjs" "$b/confirmed" > "$b/after.tsv"
node "$d/clearance.cjs" confirmed > "$b/clearance.tsv"
python3 -B "$old/cities.py" ../m323/confirmed > "$b/cities.tsv"
python3 -B "$old/bridges.py" ../m323/confirmed > "$b/verified.json"
python3 -B "$old/near.py" ../m323/confirmed > "$b/near.tsv"
node "$d/joins.cjs" > "$b/joins.tsv"
python3 -B "$old/audit.py" ../m323/confirmed > "$b/audit.tsv"
for f in route.tsv joins.tsv near.tsv audit.tsv cities.tsv measure.json wide-forks.tsv verified.json after.tsv clearance.tsv; do
  cmp "$b/$f" "$d/$f"
done
node "$d/view.cjs"
shasum -a 256 -c "$d/local.sha256"
if [[ "${PILOT:-0}" == 1 ]]; then
  input=game/map-road-fit.js
  for k in third pilot; do
    patch -s -o "$b/$k-fit.cjs" "$input" < "$d/$k.diff"
    input="$b/$k-fit.cjs"
    node "$d/preview.cjs" "$k"
    node "$d/bends.cjs" "$b/$k" > "$b/$k.tsv"
  done
  python3 -B "$old/near.py" ../m323/third > "$b/third-near.tsv"
  cmp "$b/third-near.tsv" "$d/third-near.tsv"
  shasum -a 256 -c "$d/trials.sha256"
fi

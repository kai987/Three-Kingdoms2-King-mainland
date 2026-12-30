#!/bin/bash
# From a clean checkout. Requirements and runtime ports match Map 3.20.
set -euo pipefail
d=docs/verification/map-324
old=docs/verification/map-320
b=build/m324
rev=d17d2a645297f84d903f2e226723a36475efab2a
shasum -a 256 -c "$d/SHA256SUMS"
mkdir -p "$b" build/m315/public
if [[ ! -d build/m323/confirmed ]]; then
  git worktree add --detach "$b/previous" "$rev"
  (cd "$b/previous" && npm ci --prefix tools/web-runtime --ignore-scripts &&
    npm ci --prefix tools/browser-tests --ignore-scripts && bash docs/verification/map-323/replay.sh)
  ln -s m324/previous/build/m323 build/m323
  if [[ ! -d build/m322 ]]; then ln -s m324/previous/build/m322 build/m322; fi
  if [[ ! -d build/m320 ]]; then ln -s m324/previous/build/m320 build/m320; fi
fi
shasum -a 256 -c "$old/local.sha256" docs/verification/map-323/local.sha256
# Reuse the 3.23 controls, including the Xiaopei baseline at 3.22.
h="$b/checks"
mkdir -p "$h"
for name in preview.cjs measure.cjs bends.cjs joins.cjs clearance.cjs route.py; do
  sed -e 's/m323/m324/g' -e "s/'pilot','third'/'pilot','third','single','banks'/" "docs/verification/map-323/$name" > "$h/$name"
done
if [[ ! -f "$b/native/extent.json" ]]; then
  mkdir -p "$b/native"
  if [[ -f build/m317/native/extent.json ]]; then
    cp build/m317/native/extent.json "$b/native/"
  else
    python3 -B game/build_extent.py "$b/native" --fetch
  fi
fi
node game/render_canals.cjs "$b/native" --check
cmp "$b/native/canal-wet.json" "$d/canal-wet.json"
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
REVIEW_GROUP=../m324/confirmed node "$old/scan.cjs" current
node "$d/live.cjs"
cmp "$b/before.json" "$b/after.json"
node "$h/preview.cjs" accepted
diff -qr "$b/accepted" "$b/confirmed"
node "$h/measure.cjs" confirmed
python3 -B "$h/route.py" confirmed > "$b/route.tsv"
node "$h/bends.cjs" "$b/confirmed" > "$b/after.tsv"
node "$h/clearance.cjs" confirmed > "$b/clearance.tsv"
python3 -B "$old/cities.py" ../m324/confirmed > "$b/cities.tsv"
python3 -B "$old/bridges.py" ../m324/confirmed > "$b/verified.json"
python3 -B "$old/near.py" ../m324/confirmed > "$b/near.tsv"
node "$h/joins.cjs" > "$b/joins.tsv"
python3 -B "$old/audit.py" ../m324/confirmed > "$b/audit.tsv"
python3 -B "$d/review.py" confirmed > "$b/review.tsv"
for f in review.tsv pairs.tsv route.tsv joins.tsv near.tsv audit.tsv cities.tsv measure.json wide-forks.tsv verified.json after.tsv clearance.tsv; do
  cmp "$b/$f" "$d/$f"
done
node "$d/view.cjs"
shasum -a 256 -c "$d/local.sha256"
if [[ "${PILOT:-0}" == 1 ]]; then
  for k in pilot third single banks; do
    src=game/map-road-fit.js
    if [[ $k == pilot ]]; then src="$b/previous/game/map-road-fit.js"; fi
    patch -s -o "$b/$k-fit.cjs" "$src" < "$d/$k.diff"
    if [[ $k == pilot || $k == third ]]; then
      ONLY=208-10 node "$h/preview.cjs" "$k"
      python3 -B "$old/near.py" ../m324/"$k" > "$b/$k-near.tsv"
      cmp "$b/$k-near.tsv" "$d/$k-near.tsv"
    else
      node "$h/preview.cjs" "$k"
    fi
  done
  shasum -a 256 -c "$d/trials.sha256"
fi

#!/bin/bash
# From a clean checkout. Requirements and runtime ports match Map 3.20.
set -euo pipefail
d=docs/verification/map-322
old=docs/verification/map-320
b=build/m322
rev=67e9268b0a0b4cbdba38ce64820713713649debd
shasum -a 256 -c "$d/SHA256SUMS"
mkdir -p "$b" build/m315/public
if [[ ! -d build/m321/confirmed ]]; then
  git worktree add --detach "$b/previous" "$rev"
  (cd "$b/previous" && npm ci --prefix tools/web-runtime --ignore-scripts &&
    npm ci --prefix tools/browser-tests --ignore-scripts && bash docs/verification/map-321/replay.sh)
  ln -s m322/previous/build/m321 build/m321
  if [[ ! -d build/m320 ]]; then ln -s m322/previous/build/m320 build/m320; fi
fi
shasum -a 256 -c "$old/local.sha256" docs/verification/map-321/local.sha256
python3 -B game/build_web.py
bash "$old/check.sh"
bash docs/verification/map-315/browser.sh
node tests/test_remake_map_round_bends.cjs
node "$d/bends.cjs" build/m321/confirmed > "$b/before.tsv"
cp build/m321/after.json "$b/before.json"
for f in build/m321/*-after.png; do
  cp "$f" "$b/$(basename "$f" -after.png)-before.png"
done
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
site=$!
python3 -m http.server 8956 --bind 127.0.0.1 --directory build/m315/public &
gallery=$!
trap 'kill "$site" "$gallery" 2>/dev/null || true' EXIT
REVIEW_GROUP=../m322/confirmed node "$old/scan.cjs" current
node "$d/live.cjs"
cmp "$b/before.json" "$b/after.json"
node "$d/preview.cjs" accepted
diff -qr "$b/accepted" "$b/confirmed"
node "$d/measure.cjs" confirmed
node "$d/bends.cjs" "$b/confirmed" > "$b/after.tsv"
node "$d/clearance.cjs" confirmed > "$b/clearance.tsv"
python3 -B "$old/cities.py" ../m322/confirmed > "$b/cities.tsv"
python3 -B "$old/bridges.py" ../m322/confirmed > "$b/verified.json"
python3 -B "$old/near.py" ../m322/confirmed > "$b/near.tsv"
node "$d/joins.cjs" > "$b/joins.tsv"
python3 -B "$old/audit.py" ../m322/confirmed > "$b/audit.tsv"
for f in joins.tsv near.tsv audit.tsv cities.tsv measure.json wide-forks.tsv verified.json before.tsv after.tsv clearance.tsv; do
  cmp "$b/$f" "$d/$f"
done
node "$d/view.cjs"
shasum -a 256 -c "$d/local.sha256"
if [[ "${PILOT:-0}" == 1 ]]; then
  input=game/map-road-fit.js
  for k in round4 third pilot; do
    patch -s -o "$b/$k-fit.cjs" "$input" < "$d/$k.diff"
    input="$b/$k-fit.cjs"
    node "$d/preview.cjs" "$k"
    node "$d/bends.cjs" "$b/$k" > "$b/$k.tsv"
  done
  shasum -a 256 -c "$d/trials.sha256"
fi

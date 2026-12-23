#!/bin/bash
# From a clean checkout. Requirements and runtime ports match Map 3.20.
set -euo pipefail
d=docs/verification/map-321
old=docs/verification/map-320
b=build/m321
rev=da9a91e70f0b7dcd08786cb575b870cc51a73384
shasum -a 256 -c "$d/SHA256SUMS"
mkdir -p "$b" build/m315/public
if [[ ! -d build/m320/current ]]; then
  git worktree add --detach "$b/previous" "$rev"
  (cd "$b/previous" && npm ci --prefix tools/web-runtime --ignore-scripts &&
    npm ci --prefix tools/browser-tests --ignore-scripts && bash "$old/replay.sh")
  ln -s m321/previous/build/m320 build/m320
fi
shasum -a 256 -c "$old/local.sha256"
python3 -B game/build_web.py
bash "$old/check.sh"
bash docs/verification/map-315/browser.sh
node tests/test_remake_map_bank_bends.cjs
node "$d/bends.cjs" build/m320/current > "$b/before.tsv"
cp build/m320/after.json "$b/before.json"
for f in build/m320/*-after.png; do
  cp "$f" "$b/$(basename "$f" -after.png)-before.png"
done
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
site=$!
python3 -m http.server 8956 --bind 127.0.0.1 --directory build/m315/public &
gallery=$!
trap 'kill "$site" "$gallery" 2>/dev/null || true' EXIT
REVIEW_GROUP=../m321/confirmed node "$old/scan.cjs" current
node "$d/live.cjs"
cmp "$b/before.json" "$b/after.json"
node "$d/preview.cjs" accepted
diff -qr "$b/accepted" "$b/confirmed"
node "$d/measure.cjs" confirmed
node "$d/bends.cjs" "$b/confirmed" > "$b/after.tsv"
node "$d/clearance.cjs" confirmed > "$b/clearance.tsv"
python3 -B "$old/cities.py" ../m321/confirmed > "$b/cities.tsv"
python3 -B "$old/bridges.py" ../m321/confirmed > "$b/verified.json"
python3 -B "$old/near.py" ../m321/confirmed > "$b/near.tsv"
cmp "$b/near.tsv" "$old/near.tsv"
python3 -B "$old/audit.py" ../m321/confirmed > "$b/audit.tsv"
for f in audit.tsv cities.tsv measure.json wide-forks.tsv verified.json before.tsv after.tsv clearance.tsv; do
  cmp "$b/$f" "$d/$f"
done
node "$d/view.cjs"
shasum -a 256 -c "$d/local.sha256"
if [[ "${PILOT:-0}" == 1 ]]; then
  input=game/map-road-fit.js
  for k in round4 third second pilot; do
    patch -s -o "$b/$k-fit.cjs" "$input" < "$d/$k.diff"
    input="$b/$k-fit.cjs"
    node "$d/preview.cjs" "$k"
    node "$d/bends.cjs" "$b/$k" > "$b/$k.tsv"
  done
  shasum -a 256 -c "$d/trials.sha256"
fi

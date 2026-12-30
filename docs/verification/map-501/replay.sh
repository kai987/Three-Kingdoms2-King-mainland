#!/bin/bash
# Replay with full history. The old art and survey are isolated from the candidate.
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=docs/verification/map-501
b=build/m50w
s=build/m501
t=tools/map-500-world
ref=5bc45d63803ab396059c02f745612b0ce8459634
mkdir -p "$s"
shasum -a 256 -c "$v/SHA256SUMS"
shasum -a 256 -c "$v/outputs.sha256"
if ! shasum -a 256 -c "$v/inputs.sha256" >/dev/null 2>&1; then
    upstream="$PWD/$s/previous"
    git worktree add --detach "$upstream" "$ref"
    (cd "$upstream" && docs/verification/map-500-world/replay.sh)
    for i in {410..426} 500; do
        mkdir -p build/m"$i"
        cp -R "$upstream/build/m$i/." build/m"$i/"
    done
fi
shasum -a 256 -c "$v/inputs.sha256"
export NODE_PATH="$PWD/build/m426/node_modules:$PWD/build/m325/node_modules"
if ! node -e "if(require('sharp').versions.sharp!=='0.35.6')process.exit(1)" 2>/dev/null; then
    npm install --prefix build/m426 --no-save sharp@0.35.6
fi
"$t/build.sh"
for img in "$b"/tiles/{eqc-*,world}.webp; do cmp "$img" "game/assets/map-426/${img##*/}"; done
cmp "$b/map-gis-data.js" game/map-gis-data.js
shasum -a 256 -c "$v/fields.sha256"
shasum -a 256 -c "$v/raw.sha256"
for f in exceptions.tsv seams.tsv survey.txt verify.txt marsh.txt; do diff -u "$v/$f" "$b/$f"; done
# The optional branch also recomputes all four intermediate paintings.
stages=(before after)
if [[ "${1:-}" == --stages ]]; then
    "$t/review.sh" --stages
    stages+=(relief shore grove bounded)
    for phase in relief shore grove bounded; do shasum -a 256 -c "$v/$phase.sha256"; done
fi
for phase in "${stages[@]}"; do
    for suffix in .tsv -pairs.tsv .json; do diff -u "$v/$phase$suffix" "$s/$phase$suffix"; done
done
node "$t/compare.cjs"
for pic in terrain banks; do cmp "$s/$pic.jpg" "$v/$pic.jpg"; done
"$t/test.sh"
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
if [[ ! -d tools/web-runtime/node_modules ]]; then npm ci --prefix tools/web-runtime --ignore-scripts; fi
python3 -B game/build_web.py --output "$s/site"
export PORT=18996
TK2_STATIC_TEST_PORT=$PORT node tests/browser_static_server.mjs "$s/site" >"$s/web-host.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || :' EXIT
sleep 1
kill -0 "$pid"
node "$t/live.cjs"

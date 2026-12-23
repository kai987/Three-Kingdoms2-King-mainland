#!/bin/bash
set -euo pipefail
d=docs/verification/map-d22
b=build/d22
out=build/m315/public/d22
mkdir -p "$b" "$out"
shasum -a 256 -c "$d/inputs.sha256"
if [[ -z "${NODE_PATH:-}" ]]; then
 npm install --prefix "$b" --no-save sharp@0.35.6
 export NODE_PATH="$PWD/$b/node_modules"
fi
if [[ "${LIVE:-0}" == 1 ]]; then
 node "$d/survey.cjs"
 cmp "$b/map.json" "$d/survey.json"
else
 cp "$d/survey.json" "$b/map.json"
fi
for step in guide terrain lines paint verify; do node "$d/$step.cjs"; done
cp "$d/index.html" "$out/"
if [[ "${BROWSER:-0}" == 1 ]]; then node "$d/view.cjs"; fi
shasum -a 256 "$b"/{banks.raw,plan.json,D2-2.png} "$out"/{d22,roads,terrain,original}.webp "$out/control.json"

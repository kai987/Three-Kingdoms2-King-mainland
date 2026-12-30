#!/bin/bash
set -euo pipefail
d=docs/verification/map-d22-paint
b=build/d22-paint
mkdir -p "$b"
if [[ -z "${NODE_PATH:-}" ]]; then
  npm install --prefix "$b" --no-save sharp@0.35.6
  export NODE_PATH="$PWD/$b/node_modules"
fi
if [[ ! -s build/d22/plan.json || ! -s build/d22/surface.png || ! -s build/d22/banks.raw ]]; then
  bash docs/verification/map-d22/replay.sh
fi
shasum -a 256 -c "$d/inputs.sha256"
node "$d/scene.cjs"
node "$d/audit.cjs"
shasum -a 256 "$b/D2-2.webp" "$b/placed.json"
cmp "$b/D2-2.webp" art/map-d22-paint/D2-2.webp

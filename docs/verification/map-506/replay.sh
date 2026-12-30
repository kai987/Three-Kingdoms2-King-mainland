#!/bin/bash
# Fresh checkout with full history. Keep the previous survey in its own tree.
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=docs/verification/map-506
z=build/m506
mkdir -p "$z"
shasum -a 256 -c "$v/SHA256SUMS"
if ! shasum -a 256 -c docs/verification/map-504/inputs.sha256 >/dev/null 2>&1; then
  prev="$PWD/$z/survey-tree"
  git worktree add --detach "$prev" d4881a4e5258870d9b72866eed3b0448e25b4834
  (cd "$prev" && docs/verification/map-502/replay.sh)
  for i in {410..426} 500; do
    mkdir -p "build/m$i"
    cp -R "$prev/build/m$i/." "build/m$i/"
  done
fi
shasum -a 256 -c docs/verification/map-504/inputs.sha256
source tools/map-502/env.sh
if ! node -e "if(require('sharp').versions.sharp!=='0.35.6')process.exit(1)" 2>/dev/null; then
  npm install --prefix build/m426 --no-save sharp@0.35.6
fi
tools/map-506/build.sh
for hash in inputs raw outputs masters; do shasum -a 256 -c "$v/$hash.sha256"; done
for name in anchors roads ecoregions zhuya; do cmp "$z/$name.tsv" "$v/$name.tsv"; done
tools/map-506/test.sh
tools/map-502/sync.sh

#!/bin/bash
# Run from the repository root, with Python, Node and the project's pinned Chromium installed.
set -euo pipefail
b=build/m38
d=docs/verification/map-38
export NODE_PATH="$PWD/tools/browser-tests/node_modules"
export PYTHONPATH=source:game:tests
mkdir -p "$b" build/m30
if [[ ! -d "$b/base" ]]; then
  # Use the verified historical build for the left side of every comparison.
  git worktree add --detach "$b/base-tree" c7ad552b0320616e5b855f641c4bd4976a551d48
  (cd "$b/base-tree" && npm ci --prefix tools/web-runtime --ignore-scripts && python3 -B game/build_web.py)
  cp -R "$b/base-tree/build/web" "$b/base"
fi
python3 -B game/build_extent.py "$b" --fetch
node game/render_extent.cjs "$b" --river-proof
python3 -B game/build_web.py
bash "$d/check.sh"
node docs/verification/map-37/tiles.cjs >"$b/tiles.json"
node docs/verification/map-30/seams.cjs
cp build/m30/seams.json "$b/seams.json"
# Use isolated loopback servers on 8951 (original) and 8947 (current).
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs "$b/base" &
old=$!
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
current=$!
trap 'kill "$old" "$current" 2>/dev/null || true' EXIT
node "$d/capture.cjs" --base
node "$d/capture.cjs"
node docs/verification/map-36/colour.cjs >"$b/colour3.jsonl"
bash docs/verification/map-37/browser.sh

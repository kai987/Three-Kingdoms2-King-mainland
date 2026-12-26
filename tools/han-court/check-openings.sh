#!/bin/bash
# Recreate the earlier engine without switching branches or altering working files.
set -euo pipefail
here=build/han-court
mkdir -p "$here"
old=$(mktemp -d "$here/input.XXXXXX")
trap 'rm -rf -- "$old"' EXIT
git archive a519d2ee495f51d70eca7717c338d30df994753d source/remake | tar -x -C "$old"
ln -s "$PWD/game" "$old/game"
PYTHONPATH="$old/source" python3 -B tools/han-court/baseline.py >"$here/baseline.json"
cmp docs/verification/han-court/baseline.json "$here/baseline.json"
PYTHONPATH=source python3 -B tools/han-court/compare.py >"$here/compare.json"

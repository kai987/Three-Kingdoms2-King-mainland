#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
t=tools/map-500
b=build/m500
mkdir -p "$b/site"
export PYTHONPATH="$PWD/build/m415/packages:$PWD/build/m413/packages:$PWD/build/m412/packages:$PWD/build/m411/packages:$PWD/build/m410/packages${PYTHONPATH:+:$PYTHONPATH}"
export NODE_PATH="$PWD/build/m426/node_modules:$PWD/build/m325/node_modules${NODE_PATH:+:$NODE_PATH}"
python3 -B "$t/survey.py" > "$b/regions.txt"
node "$t/paint.cjs" > "$b/fit.txt"
python3 -B "$t/verify.py" > "$b/verify.txt"
node "$t/verify.cjs" >> "$b/verify.txt"
cat "$b/regions.txt" "$b/fit.txt" "$b/verify.txt"

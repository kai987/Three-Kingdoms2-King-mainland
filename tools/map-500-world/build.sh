#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONPATH="$PWD/source:$PWD/tools/map-421:$PWD/tools/map-423:$PWD/build/m415/packages:$PWD/build/m413/packages:$PWD/build/m412/packages:$PWD/build/m411/packages:$PWD/build/m410/packages${PYTHONPATH:+:$PYTHONPATH}"
export NODE_PATH="$PWD/build/m426/node_modules:$PWD/build/m325/node_modules${NODE_PATH:+:$NODE_PATH}"
b=build/m50w
t=tools/map-500-world
mkdir -p "$b"/{raw,tiles,shots}
python3 -Bu "$t/survey.py" | tee "$b/survey.txt"
python3 -Bu "$t/marsh.py" | tee "$b/marsh.txt"
python3 -B "$t/relief.py"
node "$t/encode.cjs" prepare
clang++ -O3 -std=c++17 -ffp-contract=off -Wall -Wextra "$t/paint.cpp" -o "$b/paint"
"$b/paint"
node "$t/encode.cjs" encode
python3 -Bu "$t/verify.py" | tee "$b/verify.txt"
"$t/review.sh"
if [[ "${1:-}" == --install ]]; then
    cp "$b/tiles/"{eqc-*,world}.webp game/assets/map-426/
    cp "$b/map-gis-data.js" game/
    tools/map-502/sync.sh
fi

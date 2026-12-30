#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONPATH="$PWD/source:$PWD/tools/map-421:$PWD/tools/map-423:$PWD/build/m415/packages:$PWD/build/m413/packages:$PWD/build/m412/packages:$PWD/build/m411/packages:$PWD/build/m410/packages${PYTHONPATH:+:$PYTHONPATH}"
export NODE_PATH="$PWD/build/m426/node_modules:$PWD/build/m325/node_modules${NODE_PATH:+:$NODE_PATH}"
b=build/m50w
t=tools/map-500-world
mkdir -p "$b"/{raw,tiles,shots}
python3 -B -c "import sys; sys.path.insert(0,'tools/map-500'); import survey; survey.catalogue()"
python3 -B tools/map-500/verify.py
python3 -Bu "$t/survey.py" | tee "$b/survey.txt"
python3 -Bu "$t/marsh.py" | tee "$b/marsh.txt"
python3 -B "$t/relief.py"
node "$t/encode.cjs" prepare
clang++ -O3 -std=c++17 -ffp-contract=off -Wall -Wextra "$t/paint.cpp" -o "$b/paint"
"$b/paint" measure | tee "$b/measure.txt"
"$b/paint"
node tools/map-504/cities.cjs
node "$t/encode.cjs" encode
python3 -Bu "$t/verify.py" | tee "$b/verify.txt"
# The 5.01 historical replay still requires the exact old, unmodified
# routes. Check the 5.04 delta and retain its original image quality gates.
python3 -B tools/map-504/check.py
mkdir -p build/m501
python3 -Bu "$t/motifs.py" after | tee "$b/motifs.txt"
if [[ "${1:-}" == --install ]]; then
    cp "$b/tiles/"{eqc-*,world,normal,large,giant}.webp game/assets/map-426/
    cp "$b/map-gis-data.js" game/
    tools/map-502/sync.sh
fi

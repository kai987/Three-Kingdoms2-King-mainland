#!/bin/bash
set -euo pipefail
source tools/map-502/env.sh
z=build/m510
t=tools/map-510
mkdir -p "$z"
for layer in lakes rivers_lake_centerlines; do
  [[ -s "$z/$layer.zip" ]] || curl -fL --retry 3 "https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_$layer.zip" -o "$z/$layer.zip"
done
python3 -Bu "$t/grid.py" > "$z/grid.log" 2>&1
python3 "$t/extend.py"
clang++ -O3 -std=c++17 -ffp-contract=off -Wall -Wextra -I"$z" "$t/rim.cpp" -o "$z/rim"
"$z/rim" >"$z/render.log" 2>&1
node "$t/encode.cjs" >"$z/tiles.log" 2>&1

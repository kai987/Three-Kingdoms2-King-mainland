#!/bin/sh
set -eu
base=$1
arm=$2
url=$3
for turn in 736 721 181 1; do
  file="$base/inputs/$(printf '%03d' "$((turn-1))").json"
  if [ "$turn" = 736 ]; then file="$base/735.json"; fi
  echo "Counts $arm $turn"
  node docs/benchmarks/observer-pymalloc/profile.mjs "$url" "$file" counts "docs/benchmarks/observer-allocations/raw/counts-$turn-$arm.json" build/pyodide-42/count.so
done

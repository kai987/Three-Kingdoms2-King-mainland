#!/bin/sh
set -eu
base=$1
arm=$2
url=$3
expected=malloc
for turn in 736 721 181 1; do
  file="$base/inputs/$(printf '%03d' "$((turn-1))").json"
  if [ "$turn" = 736 ]; then file="$base/735.json"; fi
  echo "$arm $turn"
  node docs/benchmarks/observer-pyodide-runtime/receipts.mjs "$url" "$file" "$expected" "docs/benchmarks/observer-allocations/raw/$turn-$arm.json"
done

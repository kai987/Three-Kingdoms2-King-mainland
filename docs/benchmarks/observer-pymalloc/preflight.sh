#!/bin/sh
set -eu
base=$1
arm=$2
url=$3
expected=malloc
if [ "$arm" = C ]; then expected=pymalloc; fi
for turn in 736 721 181 1; do
  file="$base/inputs/$(printf '%03d' "$((turn-1))").json"
  if [ "$turn" = 736 ]; then file="$base/735.json"; fi
  echo "$arm $turn"
  node docs/benchmarks/observer-pyodide-runtime/receipts.mjs "$url" "$file" "$expected" "docs/benchmarks/observer-pymalloc/raw/$turn-$arm.json"
done

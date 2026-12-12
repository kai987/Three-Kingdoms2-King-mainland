#!/bin/sh
set -eu
base=$1
arm=$2
url=$3
out=docs/benchmarks/observer-offer-assembly/raw
for turn in 736 721 181 1; do
  file="$base/inputs/$(printf '%03d' "$((turn-1))").json"
  if [ "$turn" = 736 ]; then file="$base/735.json"; fi
  echo "Receipts $arm $turn"
  node docs/benchmarks/observer-pyodide-runtime/receipts.mjs "$url" "$file" malloc "$out/$turn-$arm.json"
  echo "Allocation count $arm $turn"
  node docs/benchmarks/observer-pymalloc/profile.mjs "$url" "$file" counts "$out/counts-$turn-$arm.json" build/pyodide-42/count.so
done

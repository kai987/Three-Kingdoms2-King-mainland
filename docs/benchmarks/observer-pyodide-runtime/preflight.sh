#!/bin/sh
set -eu
base=$1
control=$2
candidate=$3
here=docs/benchmarks/observer-pyodide-runtime
for t in 736 1 181 721; do
  if [ "$t" = 736 ]; then file="$base/735.json"; else file="$base/inputs/$(printf '%03d' "$((t-1))").json"; fi
  for arm in A B; do
    url=$control; alloc=malloc
    if [ "$arm" = B ]; then url=$candidate; alloc=mimalloc; fi
    echo "receipts $t $arm"
    node "$here/receipts.mjs" "$url" "$file" "$alloc" "$here/raw/$t-$arm.json"
  done
done

#!/bin/sh
set -eu
base=$1
arm=$2
url=$3
out=docs/benchmarks/observer-supply-batches/raw
for turn in 736 721 181 1;do
  file="$base/inputs/$(printf '%03d' "$((turn-1))").json"
  if [ "$turn" = 736 ]; then file="$base/735.json"; fi
  echo "Work profile $turn $arm"
  node docs/benchmarks/observer-supply-batches/work.mjs "$url" "$file" work "$out/work-$turn-$arm.json"
done
for i in 1 2 3; do
  node docs/benchmarks/observer-supply-batches/work.mjs "$url" "$base/735.json" batches "$out/batches-$i-$arm.json"
done

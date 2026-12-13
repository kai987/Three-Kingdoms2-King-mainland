#!/bin/sh
set -eu
base=$1
arm=$2
url=$3
out=docs/benchmarks/observer-decision-cycle/raw
for turn in 736 721 181 1;do
  file="$base/inputs/$(printf '%03d' "$((turn-1))").json"
  if [ "$turn" = 736 ]; then file="$base/735.json"; fi
  echo "Phase profile $turn $arm"
  node docs/benchmarks/observer-decision-cycle/work.mjs "$url" "$file" work "$out/work-$turn-$arm.json"
done

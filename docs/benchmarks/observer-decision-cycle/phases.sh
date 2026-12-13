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
  node docs/benchmarks/observer-pymalloc/profile.mjs "$url" "$file" phases "$out/phases-$turn-$arm.json"
done
node tools/browser-tests/attribute-saved-turn.mjs "$url" "$base/735.json" strategic-owners > "$out/owners-$arm.json"

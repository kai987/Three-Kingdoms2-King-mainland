#!/bin/sh
set -eu
here=docs/benchmarks/observer-offer-assembly
probe="$here/.work-$$.mjs"
trap 'rm -f "$probe"' EXIT
sed 's/callers/work/g' docs/benchmarks/observer-allocations/sites.mjs > "$probe"
for turn in 736 1 721 181; do
    file="$3/inputs/$(printf '%03d' "$((turn-1))").json"
    if [ "$turn" = 736 ]; then file="$3/735.json"; fi
    echo "Probe $turn $1"
    node "$probe" "$2" "$file" work "$here/raw/work-$turn-$1.json"
done

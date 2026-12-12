#!/bin/sh
set -eu
here=docs/benchmarks/observer-supply-reuse
probe="$here/.work-$$.mjs"
trap 'rm -f "$probe"' EXIT
sed 's/callers/work/g' docs/benchmarks/observer-allocations/sites.mjs > "$probe"
node "$probe" "$2" "$3" work "$here/raw/work-$1.json"

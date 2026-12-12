#!/bin/sh
set -eu
# Reuse the same isolated local-only probe runner, substituting a read-only
# observer of officer reference classification for the generic callers probe.
here=docs/benchmarks/observer-hotspots
probe="$here/.refs-$$.mjs"
trap 'rm -f "$probe"' EXIT
sed 's/callers/references/g' docs/benchmarks/observer-allocations/sites.mjs > "$probe"
node "$probe" "$2" "$3" references "$here/raw/references-$1.json"

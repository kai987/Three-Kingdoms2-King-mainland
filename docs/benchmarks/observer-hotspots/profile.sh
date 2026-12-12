#!/bin/sh
set -eu
arm=$1
url=$2
save=$3
here=docs/benchmarks/observer-hotspots
out=$here/raw
node docs/benchmarks/observer-pymalloc/profile.mjs "$url" "$save" phases "$out/phases-$arm.json"
node docs/benchmarks/observer-allocations/sites.mjs "$url" "$save" sites "$out/sites-736-$arm.json" build/alloc-44/sites.so
for detail in strategic-owners physical-functions; do
  name=owners
  if [ "$detail" = physical-functions ]; then name=functions; fi
  node tools/browser-tests/attribute-saved-turn.mjs "$url" "$save" "$detail" > "$out/$name-$arm.json"
done
sh "$here/refs.sh" "$arm" "$url" "$save"
node docs/benchmarks/observer-allocations/sites.mjs "$url" "$save" callers "$out/callers-736-$arm.json"

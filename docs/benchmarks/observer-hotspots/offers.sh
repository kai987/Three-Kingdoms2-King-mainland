#!/bin/sh
set -eu
out=docs/benchmarks/observer-hotspots/raw
for arm in A B; do
    url=$1
    if [ "$arm" = B ]; then url=$2; fi
    node tools/browser-tests/attribute-saved-turn.mjs "$url" "$3" coherent-quotes > "$out/offers-$arm.json"
done

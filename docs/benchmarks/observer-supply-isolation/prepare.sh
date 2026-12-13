#!/bin/bash
# Run from the checkout root. Use a new absolute output directory per experiment.
set -euo pipefail
out=$1 arm=$2 rev=$3
root="$out/$arm"
mkdir "$root"
git archive "$rev" game source/remake crates/march-core tests tools \
    art/map-western-range-v{1,2,3}/manifest.json \
    art/map-western-range-v3/source/road-centers-before-junctions.png | tar -xf - -C "$root"
ln -s "$PWD/docs" "$root/docs"
mkdir -p "$root/tools/web-runtime/node_modules"
cp -R tools/web-runtime/node_modules/pyodide "$root/tools/web-runtime/node_modules/"
export RUSTUP_TOOLCHAIN=1.93.0 GITHUB_SHA="$rev"
cd "$root"
python3 -B game/build_web.py --output "$out/site-$arm"
python3 -B game/build_march_core.py --check
cmp game/wasm/march_core.wasm "$out/site-$arm/wasm/march_core.wasm"

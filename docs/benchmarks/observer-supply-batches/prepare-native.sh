#!/bin/bash
# Prepare source snapshots and their separate native libraries, without modifying either checkout.
set -euo pipefail
out=$1
export RUSTUP_TOOLCHAIN=1.93.0
for arm in A B; do
    root="$out/$arm"
    mkdir "$root"
    revision=$(python3 -B -c "import json,sys;print(json.load(open(sys.argv[1]))['commit'])" "$out/site-$arm/runtime/build.json")
    git archive "$revision" source/remake crates/march-core game/build_march_core.py game/wasm |tar -xf - -C "$root"
    for name in tools docs game/data game/assets game/config;do ln -s "$PWD/$name" "$root/$name";done
    python3 -B "$root/game/build_march_core.py" --check
    cmp "$root/game/wasm/march_core.wasm" "$out/site-$arm/wasm/march_core.wasm"
done

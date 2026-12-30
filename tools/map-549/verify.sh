#!/bin/sh
# Run at the repository root. Keep controls, old saves and trial in a temporary tree.
set -eu
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=source:tests
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export CARGO_BUILD_JOBS=1 RAYON_NUM_THREADS=1 RUST_TEST_THREADS=1 UV_THREADPOOL_SIZE=1
root=$PWD
docs=docs/verification/map-549
base=1aca092a0590214def321f7c4c0576111d637621
previous=275e1e5a6287ce8771d6a4dd6da6cb906278ed46
export CARGO_TARGET_DIR="$root/build/march-core-target"
mkdir -p build/m549
scratch=$(mktemp -d "$root/build/m549/verify.XXXXXX")
trap 'rm -rf "$scratch"' EXIT
shasum -a 256 -c "$docs/SHA256SUMS"
shasum -a 256 -c docs/verification/map-547/inputs.sha256
python3 -B tools/map-549/evidence.py
while read -r hash name; do
    actual=$(git show "$base:$name" | shasum -a 256 | cut -d' ' -f1)
    test "$actual" = "$hash" || { echo "Different control $name"; exit 1; }
done < "$docs/baseline.sha256"
for commit in "$base" "$previous"; do
    mkdir -p "$scratch/$commit/game"
    git archive "$commit" source/remake crates/march-core game/build_march_core.py game/wasm | tar -xf - -C "$scratch/$commit"
    ln -s "$root/game/data" "$scratch/$commit/game/data"
    ln -s "$root/game/config" "$scratch/$commit/game/config"
    nice -n 15 python3 -B "$scratch/$commit/game/build_march_core.py" --check
done
nice -n 15 python3 -B game/build_march_core.py --check
(
    cd "$scratch"
    mkdir -p build/m547 docs/verification/map-549
    ln -s "$root/game" game
    ln -s "$root/tools" tools
    ln -s "$root/docs/verification/map-547" docs/verification/map-547
    export MARCH_CORE_BACKEND=rust
    set -- 194-06 202-06 208-10 215-08 219-07 234-02
    PYTHONPATH="$scratch/$base/source" nice -n 15 python3 -Bu tools/map-547/observe.py control-549 "$@"
    export PYTHONPATH="$root/source"
    nice -n 15 python3 -Bu tools/map-547/observe.py final-549 "$@"
    python3 -B tools/map-549/compare.py control-549
    for file in comparison.tsv changes.tsv runs.sha256 stops.tsv; do
        cmp "$root/$docs/$file" "$docs/$file"
    done
    PYTHONPATH="$scratch/$previous/source:$root/tools/map-547" nice -n 15 python3 -B - <<'PY'
from observe import cases, run
for path in cases:
    for full in (False, True):
        run('before', path, full, 2026, 0)
PY
    nice -n 15 python3 -Bu tools/map-549/restore.py
)
nice -n 15 sh tools/map-549/regress.sh
nice -n 15 sh tools/map-549/extra.sh
nice -n 15 sh tools/map-549/final.sh
nice -n 15 node tools/map-549/browser.cjs
nice -n 15 node tools/map-549/browser.cjs --survey

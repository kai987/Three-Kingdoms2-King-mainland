#!/bin/sh
# From the project root. Rebuild in isolation, without replacing any checked-in evidence.
set -eu
export PYTHONPATH=source PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 RAYON_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MARCH_CORE_BACKEND=rust
root=$PWD
base=d60f6d2e42e76139ebca2b16851636b1d172cee6
docs=docs/verification/map-550
shasum -a 256 -c "$docs/SHA256SUMS"
shasum -a 256 -c docs/verification/map-547/inputs.sha256
nice -n 15 python3 -B tools/map-550/compare.py
nice -n 15 python3 -B tools/map-550/focus.py verify
mkdir -p build
scratch=$(mktemp -d "$root/build/replay-550.XXXXXX")
trap 'rm -rf "$scratch"' EXIT
git archive "$base" source/remake | tar -xf - -C "$scratch"
mkdir -p "$scratch/build/m550" "$scratch/$docs"
ln -s "$root/game" "$scratch/game"
ln -s "$root/tools" "$scratch/tools"
ln -s "$root/build/march-core" "$scratch/build/march-core"
for name in map-547 map-547-b map-549; do
    ln -s "$root/docs/verification/$name" "$scratch/docs/verification/$name"
done
cp "$docs"/*.tsv "$docs/runs.sha256" "$docs/focus.sha256" "$docs/observations.json.gz" "$scratch/$docs/"
(
    cd "$scratch"
    export PYTHONPATH="$scratch/source"
    nice -n 15 python3 -Bu tools/map-550/run.py pilot
    grep -q 'Battle experience event does not match the previous position' build/m550/pilot-211-07-tongguan-world-2026.stop
    cp "$root/source/remake/seismic_field.py" source/remake/
    nice -n 15 python3 -Bu tools/map-550/run.py before
    export PYTHONPATH="$root/source"
    nice -n 15 python3 -Bu tools/map-550/run.py after
    extra=$(nice -n 15 python3 -B tools/map-550/compare.py --select)
    if [ -n "$extra" ]; then
        PYTHONPATH="$scratch/source" nice -n 15 python3 -Bu tools/map-550/run.py before $extra
        nice -n 15 python3 -Bu tools/map-550/run.py after $extra
    fi
    nice -n 15 python3 -B tools/map-550/compare.py --disk
    PYTHONPATH="$scratch/source" nice -n 15 python3 -Bu tools/map-550/focus.py baseline
    nice -n 15 python3 -Bu tools/map-550/focus.py final
    nice -n 15 python3 -Bu tools/map-550/focus.py repeat
    nice -n 15 python3 -B tools/map-550/focus.py disk
    nice -n 15 python3 -B tools/map-550/check.py
    for name in effects.tsv openings.tsv outside.txt saves.sha256; do
        cmp "$root/$docs/$name" "$docs/$name"
    done
)
nice -n 15 sh tools/map-550/tests.sh
nice -n 15 node tools/map-550/browser.cjs

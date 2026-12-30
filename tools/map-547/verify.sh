#!/bin/sh
# From repository root. Use a clean checkout with the baseline in Git history.
set -eu
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTHONPATH=source
base=275e1e5a6287ce8771d6a4dd6da6cb906278ed46
docs=docs/verification/map-547
work=build/m547
mkdir -p "$work"
shasum -a 256 -c "$docs/inputs.sha256"
scratch=$(mktemp -d "$work/replay.XXXXXX")
trap 'rm -rf "$scratch"' EXIT
for dir in "$scratch/old" "$scratch/trial"; do
    mkdir -p "$dir/build" "$dir/source"
    ln -s "$PWD/game" "$dir/game"
    ln -s "$PWD/build/march-core" "$dir/build/march-core"
done
git archive "$base" source/remake | tar -xf - -C "$scratch/old"
cp -R source/remake "$scratch/trial/source/"
cp "$scratch/old/source/remake/starting_garrisons.py" "$scratch/trial/source/remake/"
PYTHONPATH="$scratch/old/source" nice -n 15 python3 -Bu tools/map-547/observe.py before
PYTHONPATH="$scratch/trial/source" nice -n 15 python3 -Bu tools/map-547/observe.py after
nice -n 15 python3 -Bu tools/map-547/observe.py final
PYTHONPATH="$scratch/old/source" nice -n 15 python3 -Bu tools/map-547/observe.py before --follow-up
nice -n 15 python3 -Bu tools/map-547/observe.py final --follow-up
shasum -a 256 -c "$docs/runs.sha256"
nice -n 15 python3 -Bu tools/map-547/audit.py
nice -n 15 python3 -B tools/map-547/compare.py
shasum -a 256 -c "$docs/SHA256SUMS"
nice -n 15 sh tools/map-547/tests.sh
python3 -B tools/map-547/report.py
nice -n 15 node tools/map-547/browser.cjs

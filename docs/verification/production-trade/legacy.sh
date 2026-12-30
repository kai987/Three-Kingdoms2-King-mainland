#!/bin/sh
set -eu
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
out=build/econ
mkdir -p "$out"
old=$(mktemp -d "$out/control-XXXXXXXX")
git archive fe36efcf19dd32fe40364c43797fb7fcdece49ff source | tar -xf - -C "$old"
ln -s "$PWD/game" "$old/game"
PYTHONPATH="$old/source" python3 -B docs/verification/production-trade/legacy.py >"$out/original.txt"
PYTHONPATH=source python3 -B docs/verification/production-trade/legacy.py >"$out/current.txt"
diff -u "$out/original.txt" "$out/current.txt"

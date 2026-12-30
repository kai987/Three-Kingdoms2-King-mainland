#!/bin/sh
# From the repository root. Never patch the working tree.
set -eu
d=docs/verification/industry
mkdir -p build/industry
m=$(mktemp -d build/industry/replay-XXXXXXXX)
git archive HEAD source | tar -xf - -C "$m"
ln -s "$PWD/game" "$m/game"
case "${1:-}" in
    three|gate|spare|closing) git apply --unidiff-zero --directory="$m" "$d/$1.patch" ;;
    current) ;;
    *) echo 'usage: sh docs/verification/industry/replay.sh three|spare|gate|closing|current' >&2; exit 2 ;;
esac
export PYTHONPATH="$m/source" PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
echo "$m"
if [ "$1" = spare ]; then
    nice -n 17 python3 -B "$d/sample.py" >"$m/spare.txt"
    exit
fi
nice -n 17 python3 -B "$d/observe.py" 3 >"$m/all.jsonl"
if [ "$1" = three ]; then
    head -n 41 "$m/all.jsonl" >"$m/three.jsonl"
else
    cp "$m/all.jsonl" "$m/$1.jsonl"
fi
python3 -B "$d/compare.py" 3 <"$m/$1.jsonl"
if [ "$1" != current ]; then
    python3 -B "$d/check_rows.py" "$1" "$m/$1.jsonl"
fi

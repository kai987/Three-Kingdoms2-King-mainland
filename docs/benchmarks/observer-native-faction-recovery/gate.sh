#!/bin/sh
set -eu
stage=$1
save=$2
out=$3
control=$4
candidate=$5
case "$stage" in
 screen) labels="control candidate candidate control candidate control control candidate" ;;
 confirm) labels="candidate control control candidate control candidate candidate control control candidate candidate control candidate control control candidate" ;;
 *) exit 2 ;;
esac
i=0
for label in $labels; do
 i=$((i+1))
 if [ "$label" = control ]; then url=$control; else url=$candidate; fi
 file="$out/$stage-$i-$label.json"
 if [ -e "$file" ]; then echo "Output already exists: $file" >&2; exit 2; fi
 node tools/browser-tests/measure-saved-turn.mjs "$url" "$save" 3 > "$file"
done
python3 -B docs/benchmarks/observer-prepared-cargo-evaluation/recompute.py "$out" --stage "$stage" > "$out/$stage.json"

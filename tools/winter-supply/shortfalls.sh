#!/bin/sh
set -eu
before=$1
out=$2
python3 -c 'import json; print("\n".join(f"{c} {s}" for c,s in json.load(open("docs/verification/winter-supply/plan.json"))["postHoc"]))' |
while read -r case_id seed; do
    PYTHONPATH="$before:$PYTHONPATH" python3 tools/winter-supply/shortfalls.py old "$case_id" "$seed" "$out" &
    old=$!
    python3 tools/winter-supply/shortfalls.py new "$case_id" "$seed" "$out"
    wait "$old"
done

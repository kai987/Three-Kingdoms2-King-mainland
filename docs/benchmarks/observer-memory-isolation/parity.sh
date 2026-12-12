#!/bin/sh
set -eu
base=$1
a=$2
b=$3
here=docs/benchmarks/observer-memory-isolation
out="$here/raw"
for turn in 736 721 181 1;do
    file="$base/inputs/$(printf '%03d' "$((turn-1))").json"
    if [ "$turn" = 736 ];then file="$base/735.json";fi
    for arm in A B;do
        url=$a
        if [ "$arm" = B ];then url=$b;fi
        echo "Checking $turn $arm"
        node docs/benchmarks/observer-pyodide-runtime/receipts.mjs "$url" "$file" malloc "$out/$turn-$arm.json"
    done
done
python3 -B "$here/verify.py" parity

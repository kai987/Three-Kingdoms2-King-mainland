#!/bin/sh
set -eu
base=$1
arm=$2
url=$3
mode=$4
here=docs/benchmarks/observer-resident-planning
for turn in 736 721 181 1;do
    file="$base/inputs/$(printf '%03d' "$((turn-1))").json"
    if [ "$turn" = 736 ];then file="$base/735.json";fi
    echo "Checking $mode $turn $arm"
    case "$mode" in
        receipts) node docs/benchmarks/observer-pyodide-runtime/receipts.mjs "$url" "$file" malloc "$here/raw/$turn-$arm.json";;
        transfer) node "$here/transfer.mjs" "$url" "$file" "$here/raw/transfer-$turn-$arm.json";;
        *) exit 2;;
    esac
done

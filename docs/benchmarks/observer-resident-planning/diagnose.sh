#!/bin/sh
set -eu
base=$1
control=$2
candidate=$3
here=docs/benchmarks/observer-resident-planning
for turn in 736 1 721 181; do
    file="$base/inputs/$(printf '%03d' "$((turn-1))").json"
    if [ "$turn" = 736 ];then file="$base/735.json";fi
    case "$turn" in
      736|721) order="A B";;
      *) order="B A";;
    esac
    for arm in $order; do
        url=$control
        if [ "$arm" = B ];then url=$candidate;fi
        echo "Transfer $turn $arm"
        node "$here/transfer.mjs" "$url" "$file" "$here/raw/transfer-$turn-$arm.json"
    done
done

#!/bin/sh
# Three new restore pairs exclusively for the call-cost investigation.
# The instrumented worker never contributes a latency sample.
set -eu
here=docs/benchmarks/observer-resident-planning
for i in 1 2 3;do
    order="A B"
    if [ "$i" = 2 ];then order="B A";fi
    for arm in $order;do
        url=$2
        if [ "$arm" = B ];then url=$3;fi
        echo "Diagnostic $arm $i"
        node "$here/transfer.mjs" "$url" "$1/735.json" "$here/raw/recheck-$arm-$i.json" --once
    done
done
python3 -B "$here/july-cost.py" > "$here/july-cost.json"

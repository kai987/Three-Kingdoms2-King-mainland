#!/bin/sh
set -eu
e=docs/benchmarks/observer-negative-lane-optimization
d=${1:?scratch}; s=${2:?save}; a=docs/benchmarks/observer-runtime-architecture; n=docs/benchmarks/observer-native-faction-recovery
for k in A B; do
 url=$3; if [ "$k" = B ]; then url=$4; fi
 for pair in ordered:True:1 integrated:False:3; do
   name=${pair%%:*}; rest=${pair#*:}; flag=${rest%:*}; reps=${rest#*:}
   { echo "DETAIL=$flag"; cat "$e/integrated.py"; } >"$d/$name.py"
   node "$n/measure.mjs" "$url" "$s" "$e/raw/$name-$k.json" "$d/$name.py" "$reps"
 done
 node "$a/browser.mjs" "$url" "$s" A receipts "$e/raw/receipts-$k.json"
 node "$a/browser.mjs" "$url" "$s" A timing "$e/raw/views-$k.json"
 node docs/benchmarks/observer-incremental-forecast-quotes/faults.mjs "$url" "$s" "$e/raw/faults-$k.json"
 node "$n/lifecycle.mjs" "$url" "$s" "$e/raw/lifecycle-$k.json" control
done

#!/bin/sh
# Same isolated processes and source snapshots as the archived comparison.
set -eu
out=$1
input=$2
here="$PWD/docs/benchmarks/observer-allocations"
for arm in A B; do
    test ! -e "$out/years-$arm"
done
(cd "$out/A"; sh "$here/campaigns.sh" "$input" "$out/years-A") &
pid_a=$!
(cd "$out/B"; sh "$here/campaigns.sh" "$input" "$out/years-B") &
pid_b=$!
wait "$pid_a"
wait "$pid_b"
"${PYTHON:-python3}" -B "$here/check_campaigns.py" "$out/years-A" "$out/years-B"

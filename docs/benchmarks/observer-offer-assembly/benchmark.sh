#!/bin/sh
set -eu
base=$1
control=$2
candidate=$3
other=$4
here=docs/benchmarks/observer-offer-assembly
prev=docs/benchmarks/observer-allocations
gate=docs/benchmarks/observer-native-faction-recovery/gate.sh
out=$here/raw
python3 -B "$here/verify.py" --profile > "$here/profiles.json"
test ! -e "$out/windows.jsonl"
node tools/browser-tests/compare-supply-windows.mjs "$control" "$candidate" \
  "$base/inputs/000.json" "$base/inputs/180.json" "$base/inputs/720.json" "$base/735.json" > "$out/windows.jsonl"
echo 'Completed four paired five-turn windows'
sh "$gate" screen "$base/735.json" "$out" "$control" "$candidate"
if python3 -c 'import json,sys;sys.exit(not json.load(open(sys.argv[1]))["passed"])' "$out/screen.json"; then
  echo 'Screen passed. Running independent confirmation.'
  sh "$gate" confirm "$base/735.json" "$out" "$control" "$candidate"
fi
count=$(python3 -B "$here/verify.py" --turns)
echo "Timing complete, $count memory turns per build"
# Only redirect the output directory. Keep the archived recovery and
# memory probes unchanged, including their compact-save restart checks.
sed "s|out=$prev/raw|out=$out|" "$prev/recovery.sh" | sh -s -- "$base" "$control" "$candidate"
sed "s|out=$prev/raw|out=$out|" "$prev/memory.sh" | sh -s -- "$base" "$control" "$candidate" "$other" "$count"
python3 -B "$here/verify.py" > "$here/results.json"

#!/bin/sh
set -eu
base=$1
control=$2
candidate=$3
here=docs/benchmarks/observer-pyodide-runtime
gate=docs/benchmarks/observer-native-faction-recovery/gate.sh
out=$here/raw
python3 -B "$here/compare.py"
test ! -e "$out/windows.jsonl"
node tools/browser-tests/compare-supply-windows.mjs "$control" "$candidate" \
 "$base/inputs/000.json" "$base/inputs/180.json" "$base/inputs/720.json" "$base/735.json" > "$out/windows.jsonl"
echo 'Completed four paired five-turn windows'
sh "$gate" screen "$base/735.json" "$out" "$control" "$candidate"
if python3 -c 'import json,sys;sys.exit(not json.load(open(sys.argv[1]))["passed"])' "$out/screen.json"; then
  echo 'Screen passed. Running independent confirmation.'
  sh "$gate" confirm "$base/735.json" "$out" "$control" "$candidate"
fi

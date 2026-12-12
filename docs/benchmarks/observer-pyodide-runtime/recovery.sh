#!/bin/sh
set -eu
base=$1
out=docs/benchmarks/observer-pyodide-runtime/raw
control=$2
candidate=$3
for device in desktop touch; do
  for letter in A B; do
    url=$control
    if [ "$letter" = B ]; then url=$candidate; fi
    echo "Recovery $device $letter"
    node tools/browser-tests/smoke-supply-view.mjs "$url" "$base/735.json" "$device" > "$out/recovery-$device-$letter.json"
  done
done

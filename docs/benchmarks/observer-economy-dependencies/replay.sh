#!/bin/bash
set -euo pipefail
base=$1 arm=$2 url=$3
root=docs/benchmarks
out="$root/observer-economy-dependencies/raw"
for t in 736 721 181 1; do
  file="$base/inputs/$(printf '%03d' "$((t-1))").json"
  if [ "$t" = 736 ]; then file="$base/735.json"; fi
  echo "Replay $arm $t"
  node "$root/observer-pyodide-runtime/receipts.mjs" "$url" "$file" malloc "$out/$t-$arm.json"
  node "$root/observer-supply-batches/work.mjs" "$url" "$file" work "$out/work-$t-$arm.json"
done
for device in desktop touch; do
  echo "Recovery $arm $device"
  node tools/browser-tests/smoke-supply-view.mjs "$url" "$base/735.json" "$device" > "$out/recovery-$device-$arm.json"
done

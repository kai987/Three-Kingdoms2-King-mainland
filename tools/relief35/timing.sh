#!/bin/bash
set -euo pipefail
root=${1:?Provide a new test directory with base/source and turn99.json.gz}
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust PYTHONDONTWRITEBYTECODE=1
python3 -B tools/trade34/speed.py "$root/base/source" "$root/speed-final.json" >"$root/speed-final.log" 2>&1
python3 -B tools/relief35/late.py "$root/base/source" "$root" >"$root/speed-late.log" 2>&1

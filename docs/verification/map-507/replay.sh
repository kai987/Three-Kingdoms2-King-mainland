#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
source tools/map-502/env.sh
v=docs/verification/map-507
t=tools/map-507
z=build/m507
mkdir -p "$z"
shasum -a 256 -c "$v/inputs.sha256"
python3 -B "$t/fetch.py"
shasum -a 256 -c "$v/terrain.sha256" > "$z/terrain-check.log"
if [ -f "$z/pleiades.zip" ]; then
  shasum -a 256 -c "$v/gazetteer-download.sha256"
  python3 -B "$t/places.py"
  shasum -a 256 -c "$v/inputs.sha256"
fi
python3 -B "$t/terrain.py"
python3 -B "$t/survey.py"
# Preserve any live results and evaluate the archived samples separately.
python3 -B "$t/results.py" "$v"
"$t/test.sh"
shasum -a 256 -c "$v/SHA256SUMS"

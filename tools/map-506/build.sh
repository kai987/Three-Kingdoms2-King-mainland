#!/bin/bash
# See docs/verification/map-506 for the 4.26 survey and 5.00-5.04 inputs.
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
b=build/m50w
z=build/m506
tt=tools/map-506
mkdir -p "$b" "$z"/{eco,shots,sprites} "$z"/{spring,summer,autumn,winter}/{raw,tiles}
if [[ ! -f "$z/Ecoregions2017.zip" ]]; then
  curl -fsSL --retry 3 https://storage.googleapis.com/teow2016/Ecoregions2017.zip -o "$z/eco.part"
  mv "$z/eco.part" "$z/Ecoregions2017.zip"
fi
echo "be36d6209e443038d02e309f0447c6e7f2a62f5fe60c605ffe90d064952f2a60  $z/Ecoregions2017.zip" | shasum -a 256 -c -
unzip -oq "$z/Ecoregions2017.zip" -d "$z/eco"
python3 -B -c "import sys; sys.path.insert(0,'tools/map-500'); import survey; survey.catalogue()"
python3 -B tools/map-500/verify.py
for step in survey marsh relief; do python3 -Bu "tools/map-500-world/$step.py"; done
node tools/map-500-world/encode.cjs prepare
for step in shore ecology centres tiers; do python3 -Bu "$tt/$step.py" | tee "$z/$step.log"; done
node "$tt/roads.cjs" | tee "$z/roads.log"
node "$tt/cities.cjs" | tee "$z/sprites.log"
node "$tt/prepare.cjs"
clang++ -O3 -std=c++17 -ffp-contract=off -Wall -Wextra "$tt/world.cpp" -o "$z/world"
"$z/world"
node "$tt/encode.cjs" | tee "$z/encode.log"
python3 -Bu "$tt/check.py" | tee "$z/check.log"
"$tt/export.sh" | tee "$z/masters.sha256"
if [[ "${1:-}" == --install ]]; then
  "$tt/install.sh"
  "$tt/test.sh"
  tools/map-502/sync.sh
fi

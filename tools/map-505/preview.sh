#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
in=docs/verification/map-505
out=build/m503/public/map505
mkdir -p "$out"/{shots,assets}
cp "$in"/shots/*.jpg "$out/shots/"
cp game/assets/map-{river-boat,river-guard,sea-junk,sea-tower,quay-ferry,quay-river,quay-sea}.webp "$out/assets/"
sed 's|../../../game/assets/|assets/|g' "$in/index.html" >"$out/index.html"

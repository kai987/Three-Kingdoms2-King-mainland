#!/bin/sh
# Run from the project root with the approved Zhou Yu master PNG.
set -eu
src=${1:?supply the Zhou Yu master PNG}
out=game/assets/loading
cwebp -quiet -m 5 -metadata none -resize 1672 941 -q 72 "$src" -o "$out/red-fleet.webp"
cwebp -quiet -m 5 -metadata none -resize 1672 941 -q 86 "$src" -o "$out/refined/red-fleet.webp"
cwebp -quiet -m 5 -metadata none -resize 3840 2160 -q 90 "$src" -o "$out/4k/red-fleet.webp"

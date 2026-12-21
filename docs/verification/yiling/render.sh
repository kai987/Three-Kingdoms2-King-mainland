#!/bin/sh
# Run from the repository root with the original Yiling painting.
set -eu
src=${1:?provide the Yiling master PNG}
out=game/assets/loading/history
cwebp -quiet -m 5 -q 86 -metadata none -resize 1672 941 "$src" -o "$out/yiling.webp"
cwebp -quiet -m 5 -q 90 -metadata none -resize 3840 2160 "$src" -o "$out/4k/yiling.webp"

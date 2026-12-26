#!/bin/sh
# Run from repository root. Original plates are 1254 x 1254. Inset each tile
# by at least four pixels to avoid sampling the adjacent tile in the encoder.
set -eu
for sheet in 1 2 3 4 6 7; do
    index=$sheet
    if [ "$sheet" -gt 5 ]; then index=$((sheet-1)); fi
    for tile in 0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
        x=$(( (tile % 4 * 1254 / 4 + 6) / 2 * 2 ))
        y=$(( (tile / 4 * 1254 / 4 + 6) / 2 * 2 ))
        slot=$(printf '%02d' "$(( (index-1) * 16 + tile + 1 ))")
        cwebp -quiet -q 90 -crop "$x" "$y" 302 302 -resize 224 224 "art/families/$sheet.png" -o "game/assets/frontier/kin-$slot.webp"
    done
done
# Two alternate portraits after the comparison of the first four plates.
cwebp -quiet -q 90 -crop 6 6 614 614 -resize 224 224 art/families/5.png -o game/assets/frontier/kin-22.webp
cwebp -quiet -q 90 -crop 634 6 614 614 -resize 224 224 art/families/5.png -o game/assets/frontier/kin-31.webp

#!/bin/sh
# Preserve the original alpha. At maximum zoom the vessel images are
# smaller than 260 CSS pixels across, even on a 4K monitor.
set -eu
sheet=game/map-source/merchant-vessels.png
cwebp -quiet -q 95 -m 6 -crop 0 246 850 550 -resize 425 275 "$sheet" -o game/assets/map-river-boat.webp
cwebp -quiet -q 95 -m 6 -crop 860 0 914 854 -resize 457 427 "$sheet" -o game/assets/map-sea-junk.webp
cwebp -quiet -q 93 -m 6 -crop 636 636 608 608 game/map-source/valleys.png -o game/assets/map-canal-ripples.webp

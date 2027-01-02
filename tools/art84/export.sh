#!/bin/sh
# Full-width native crops. The second and third columns give the crop origin
# and visually identified top of the bun in the original tall painting.
set -eu
while read -r name top hair; do
    gap=$((hair - top))
    test "$gap" -ge 52 && test "$gap" -le 102
    cwebp -quiet -crop 0 "$top" 1024 1024 -m 6 -q 92 \
        "docs/verification/art84/raw/$name.png" -o "game/assets/officers/historical-lady-$name.webp"
done <<'CROPS'
qiu 238 324
liu 210 300
cai 280 363
yuan 116 194
zhou 94 153
donggui 122 188
CROPS

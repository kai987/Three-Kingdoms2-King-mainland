#!/bin/sh
# Encode four native square tiles. Leave two pixels on each side of each seam.
set -eu
pack() {
  cwebp -quiet -q 94 -crop "$2" "$3" 622 622 docs/verification/han-court/portraits.png -o "game/assets/officers/$1.webp"
}
pack historical-han-ling 2 2
pack historical-han-shao 630 2
pack historical-han-xian 2 630
pack later/historical-han-xian 630 630

#!/bin/sh
# Source pixels, left/top inclusive, right/bottom exclusive. Keep transparent edges.
set -eu
cd "$(dirname "$0")/../.."
mkdir -p game/assets/oil
while read -r sheet key x y right bottom; do
 cwebp -quiet -m 6 -q 93 -alpha_q 100 -crop "$x" "$y" "$((right-x))" "$((bottom-y))" \
   "art/oil-ui/$sheet.png" -o "game/assets/oil/$key.webp"
done <<'RECTS'
buildings giant 0 6 378 362
buildings large 380 10 734 362
buildings normal 750 60 1070 358
buildings outpost 1096 18 1448 358
buildings gate 0 378 374 710
buildings mine 376 380 730 710
buildings forge 732 409 1090 710
buildings granary 1096 405 1448 710
buildings quay-sea 0 718 370 1086
buildings quay-river 376 768 730 1086
buildings quay-ferry 744 790 1062 1086
buildings watch 1100 718 1448 1086
units infantry 8 54 356 358
units cavalry 358 42 718 358
units wagon 718 132 1076 356
units caravan 1080 130 1448 358
units merchant-river 6 470 360 664
units guard-river 362 428 722 666
units merchant-sea 722 380 1074 666
units guard-sea 1076 406 1448 670
units tent 0 732 358 1086
units salt 362 854 718 1086
units weaving 720 744 1078 1086
units shipyard 1080 816 1448 1086
workshops stable 4 36 352 343
workshops timber 368 38 717 343
workshops tea 730 38 1074 343
workshops spice 1090 38 1442 343
workshops cart 4 391 356 698
workshops bow 365 391 720 698
workshops shield 728 391 1078 698
workshops catapult 1088 391 1444 698
workshops well 4 750 356 1063
workshops fire 365 750 720 1063
workshops hall 728 750 1080 1063
workshops depot 1086 750 1448 1063
RECTS

#!/bin/sh
set -eu
for name in officer-unrest court-decision; do
  cwebp -quiet -q 92 -m 6 -sharp_yuv "docs/verification/civic/art/$name.png" -o "game/assets/event-scenes/$name.webp"
  dwebp "game/assets/event-scenes/$name.webp" -o /dev/null
done

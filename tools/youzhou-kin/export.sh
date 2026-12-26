#!/bin/bash
# Run in the repository root with libwebp. Retain the original full-size plates.
set -euo pipefail
raw=docs/verification/youzhou-kin/art
out=${1:-game/assets}
mkdir -p "$out/frontier" "$out/event-scenes"
for sheet in {0..10}; do
  for cell in {0..23}; do
    number=$((97 + 24*sheet + cell))
    # Remove the outer eight pixels of each cell to keep adjoining tiles out.
    cwebp -quiet -crop "$((cell%6*256+8))" "$((cell/6*256+8))" 240 240 \
      -resize 224 224 -q 91 -m 6 "$raw/kinimg$sheet.png" -o "$out/frontier/kin-$number.webp"
  done
done
scenes=(zhuo guangyang zoujing)
for i in 0 1 2; do
  cwebp -quiet -q 91 -m 6 "$raw/youevent$i.png" -o "$out/event-scenes/historical-arc-${scenes[$i]}.webp"
done
# Existing 188-03 gallery painting, crop the court audience for the event banner.
cwebp -quiet -crop 0 370 3840 1280 -resize 2172 724 -q 91 -m 6 \
  "game/assets/loading/history/4k/record-004.webp" -o "$out/event-scenes/historical-arc-zhoumu.webp"

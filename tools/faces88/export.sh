#!/bin/sh
# Run from the repository root. Output is staged for inspection before install.
set -eu
V=docs/verification/faces88
out=build/faces88/export
mkdir -p "$out"
tail -n +2 "$V/crops.csv" | while IFS=, read -r key sheet x y side hair; do
  test $((x % 2 + y % 2)) = 0
  gap=$(((hair-y)*100))
  test "$gap" -ge "$((side*5))" && test "$gap" -le "$((side*10))" || exit 1
  cwebp -quiet -crop "$x" "$y" "$side" "$side" -m 6 -q 92 \
      "$V/raw/$sheet.png" -o "$out/$key.webp"
done
for key in world-okjeo-chief world-matsura-chief; do
  cwebp -quiet -resize 176 176 -m 6 -q 92 "$out/$key.webp" -o "$out/thumb-$key.webp"
done

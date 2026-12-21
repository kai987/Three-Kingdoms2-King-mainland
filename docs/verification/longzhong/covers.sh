#!/bin/sh
set -eu
out=game/assets/loading/history
shasum -a 256 -c docs/verification/longzhong/covers.sha256
while read -r key file; do
    cwebp -quiet -m 5 -q 86 -metadata none -resize 1672 941 "$file" -o "$out/$key.webp"
    cwebp -quiet -m 5 -q 90 -metadata none -resize 3840 2160 "$file" -o "$out/4k/$key.webp"
done <<'ART'
baima generated_images/exec-cd4a3bf7-15b4-4624-ad38-ebbb03c02f2d.png
longzhong generated_images/exec-b36d96e1-e644-471d-ab16-18ac7fcee625.png
xiaoyao generated_images/exec-60b16f6d-cea5-406d-9773-68c3d49fd17b.png
white-robes generated_images/exec-170c4331-50f8-483d-95f1-a8dc73cc9287.png
ART
cwebp -quiet -m 5 -q 88 -metadata none -resize 2172 724 generated_images/exec-9d1e7ac3-1ed5-4e1b-84a4-e2815980ba47.png -o game/assets/event-scenes/historical-arc-longzhong.webp

#!/bin/sh
set -eu
out=game/assets/loading/history
cover=generated_images/exec-a2be5750-023e-4828-ab20-30595a52f38a.png
council=generated_images/exec-ebd021ed-03db-48e2-b979-ffe3b3d6ab1c.png
shasum -a 256 -c docs/verification/ganlu/sources.sha256
cwebp -quiet -m 5 -q 86 -metadata none -resize 1672 941 "$cover" -o "$out/ganlu.webp"
cwebp -quiet -m 5 -q 90 -metadata none -resize 3840 2160 "$cover" -o "$out/4k/ganlu.webp"
cwebp -quiet -m 5 -q 88 -metadata none -resize 2172 724 "$council" -o game/assets/event-scenes/historical-arc-ganlu.webp

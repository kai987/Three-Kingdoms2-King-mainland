#!/bin/sh
set -eu
out=game/assets/loading/history
shasum -a 256 -c docs/verification/cover-order/sources.sha256
encode() {
    key=$1 file=$2
    cwebp -quiet -m 5 -q 86 -metadata none -resize 1672 941 "$file" -o "$out/$key.webp"
    cwebp -quiet -m 5 -q 90 -metadata none -resize 3840 2160 "$file" -o "$out/4k/$key.webp"
}

# Use the first painting's unscaled portrait in the final mounted scene.
scene=generated_images/exec-474c53db-f63d-47a2-8f9b-7611b3f6d43e.png
portrait=generated_images/exec-dac5e781-be77-4480-bb2f-09950969bee8.png
tmp=$(mktemp -d)
trap 'rm -f "$tmp/baima.png"; rmdir "$tmp"' EXIT
ffmpeg -v error -nostdin -i "$scene" -i "$portrait" -filter_complex \
    "[0]format=gbrp[s];[1]format=gbrp[p];[s][p]blend=all_expr='A+(B-A)*clip(min(86-abs(X-1130),103-abs(Y-178))/20,0,1)',format=rgb24" \
    -frames:v 1 "$tmp/baima.png"
encode baima "$tmp/baima.png"
encode eight-formations generated_images/exec-559737cf-3981-40df-8de9-429242a70e26.png
encode wooden-ox generated_images/exec-d49a2034-9696-4b36-90e6-adf5c41dd213.png

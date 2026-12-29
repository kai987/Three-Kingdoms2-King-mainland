#!/bin/sh
# Derived previews only. Leave both sizes of each master untouched.
set -eu
cd "$(dirname "$0")/../../game/assets/loading"
mkdir -p chapters
for src in history/[0-9][0-9][0-9]-*.webp; do
  dwebp -quiet "$src" -ppm -o - | cwebp -quiet -q 87 -resize 512 288 -o "chapters/${src##*/}" -- -
done

#!/bin/sh
# From the repository root, provide the retained master images in manifest order.
set -eu
manifest=docs/verification/cover-chronology/source.sha256
shasum -a 256 -c "$manifest"
set -- zhang-jiao changshe guangzong spring-town winter-beacon river-dusk 217-07
while read -r hash src; do
 key=$1
 shift
 out=game/assets/loading
 case "$key" in
  zhang-jiao|changshe|guangzong|217-07)
   out="$out/history"
   preview="$out/$key.webp" ;;
  *)
   cwebp -quiet -m 5 -q 72 -metadata none -resize 1672 941 "$src" -o "$out/$key.webp"
   preview="$out/refined/$key.webp" ;;
 esac
 cwebp -quiet -m 5 -q 86 -metadata none -resize 1672 941 "$src" -o "$preview"
 cwebp -quiet -m 5 -q 90 -metadata none -resize 3840 2160 "$src" -o "$out/4k/$key.webp"
done < "$manifest"
test "$#" -eq 0

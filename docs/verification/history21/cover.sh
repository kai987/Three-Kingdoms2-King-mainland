#!/bin/sh
set -eu
sha_file=docs/verification/history21/cover.sha256
shasum -a 256 -c "$sha_file"
detail=$(cut -c67- "$sha_file")
mkdir -p build/history21
ffmpeg -nostdin -loglevel error -y -threads 1 -i "$detail" -filter_threads 1 -vf 'scale=3838:2160:flags=lanczos,format=rgb24,pad=3840:2160:1:0,fillborders=left=1:right=1:mode=smear' -frames:v 1 -threads 1 build/history21/279-11.png
cwebp -quiet -m 5 -q 90 -metadata none build/history21/279-11.png -o game/assets/loading/history/4k/279-11.webp
cwebp -quiet -m 5 -q 86 -metadata none -resize 1672 941 "$detail" -o game/assets/loading/history/279-11.webp

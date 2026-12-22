#!/bin/sh
# Encode the approved poses from the original plates, with localized ImageGen detail.
set -eu
d=docs/verification/court-38
out=game/assets/loading
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
scene=generated_images/exec-474c53db-f63d-47a2-8f9b-7611b3f6d43e.png
portrait=generated_images/exec-dac5e781-be77-4480-bb2f-09950969bee8.png
fleet=generated_images/exec-9f832c35-ee81-42bf-b365-2308c3171687.png
plate=build/ui44/delivery/素材/03-redrawn/red-cliffs.png
shasum -a 256 -c "$d/plates.sha256"
left=generated_images/exec-ebe3142e-7774-491c-ba74-9c4ffab65944.png
right=generated_images/exec-70b98e77-d6ec-4d6d-afd6-1916ad61ea84.png
# Work at delivery resolution to retain the high-resolution eyes. Feather
# the original portrait, the falling parasol with the rider, and the near face.
ffmpeg -nostdin -v error -i "$scene" -i "$portrait" -i "$left" -i "$right" -filter_complex "
 [0]scale=3840:2160:flags=lanczos,format=gbrp[s];[1]scale=3840:2160:flags=lanczos,format=gbrp[p];
 [2]scale=1493:1412:flags=lanczos,format=gbrp,pad=3840:2160:528:418[l];
 [3]scale=671:987:flags=lanczos,format=gbrp,pad=3840:2160:3169:918[r];
 [s][p]blend=all_expr='A+(B-A)*clip(min(197-abs(X-2595),236-abs(Y-409))/46,0,1)'[a];
 [a][l]blend=all_expr='A+(B-A)*clip(min(min(X-528,2021-X),min(Y-418,1830-Y))/67,0,1)'[b];
 [b][r]blend=all_expr='A+(B-A)*clip((177-hypot(X-3737,Y-1452))/49,0,1)',format=rgb24" -frames:v 1 "$tmp/baima.png"
encode(){
 cwebp -quiet -m 5 -q "$2" -metadata none -resize "$3" "$4" "$1" -o "$out/$5.webp"
}
encode "$plate" 78 1672 941 red-fleet
encode "$plate" 91 1672 941 refined/red-fleet
encode "$fleet" 92 3840 2160 4k/red-fleet
encode "$tmp/baima.png" 91 1672 941 history/baima
encode "$tmp/baima.png" 93 3840 2160 history/4k/baima

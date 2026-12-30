#!/bin/sh
# Reuse the approved Guan Yu portrait and the existing cover encoder.
# Run in a staging directory so no other episode can be re-encoded.
set -eu
d=docs/verification/baima-rider
shasum -a 256 -c "$d/sources.sha256"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/game/assets/loading/history/4k"
ln -s "$PWD/generated_images" "$tmp/generated_images"
sed -e '/^shasum /d' \
    -e 's/^scene=.*/scene=generated_images\/exec-084bbaa2-4c71-47a4-ac7a-f64e80134a4a.png/' \
    -e '/^encode baima /q' docs/verification/cover-order/render.sh >"$tmp/render.sh"
(cd "$tmp" && sh render.sh)
out=game/assets/loading/history
for file in baima.webp 4k/baima.webp; do
    cp "$tmp/$out/$file" "$out/$file"
done

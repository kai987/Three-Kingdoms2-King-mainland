#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
dest=build/m503/public/map506
src=build/m506
mkdir -p "$dest"/{spring,summer,autumn,winter,shots,sprites}
cp tools/map-506/{index.html,viewer.js} "$dest/"
cp "$src"/shots/*.jpg "$dest/shots/"
cp "$src"/sprites/*.webp "$dest/sprites/"
for season in spring summer autumn winter; do
  for f in "$src/$season/tiles/"*.webp; do
    target="$dest/$season/${f##*/}"
    if [[ ! "$f" -ef "$target" ]]; then ln -f "$f" "$target"; fi
  done
  if [[ ! "$src/masters/$season.jpg" -ef "$dest/$season.jpg" ]]; then
    ln -f "$src/masters/$season.jpg" "$dest/$season.jpg"
  fi
done

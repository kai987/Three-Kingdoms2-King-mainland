#!/bin/bash
# Run at repo root. The historical candidates differ only in tracked Python code.
set -euo pipefail
assets=${1:?Extract the evidence first}
target=${2:?Choose a new directory}
revision=$(python3 -c 'import json;print(json.load(open("docs/verification/relief35/plan.json"))["base"])')
mkdir -p "$target"
for arm in base first relief final market cash safecash island islandcash island-fast islandcash-fast timed; do
  dest="$target/$arm"
  mkdir "$dest"
  git archive "$revision" source | tar -x -C "$dest"
  ln -s "$PWD/game" "$dest/game"
  mkdir "$dest/build"
  ln -s "$PWD/build/march-core" "$dest/build/march-core"
  case "$arm" in
    base) continue;;
    island-fast) patches="market island speed-extra";;
    islandcash-fast) patches="market cash-extra repair island speed-extra";;
    island) patches="market island";;
    islandcash) patches="market cash-extra repair island";;
    safecash) patches="market cash-extra repair";;
    cash) patches="market cash-extra";;
    timed) patches="market speed-extra";;
    *) patches="$arm";;
  esac
  for file in $patches; do
    patch -s -p1 -d "$dest" < "$assets/$file.patch"
  done
done

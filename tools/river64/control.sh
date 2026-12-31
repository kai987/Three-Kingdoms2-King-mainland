#!/bin/sh
set -eu
work=build/river64/control
for season in spring summer autumn winter; do mkdir -p "$work/$season"; done
cp build/m554/survey.h "$work/"
sed 's@build/m554/@build/river64/control/@g' build/m554/draw.cpp > "$work/draw.cpp"
clang++ -std=c++17 -O3 -ffp-contract=off -Itools/map-512 -Itools/map-548 -Itools/map-553 "$work/draw.cpp" -o "$work/draw"
"$work/draw" 64 65

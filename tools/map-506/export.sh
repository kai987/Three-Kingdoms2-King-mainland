#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
z=build/m506
mkdir -p "$z/masters"
clang++ -std=c++17 -Wall -Wextra -O2 tools/map-506/export.cpp -o "$z/export"
for name in spring summer autumn winter; do
  file="$z/masters/$name.jpg"
  "$z/export" "$z/$name/raw" | cjpeg -quality 92 -sample 1x1 -outfile "$file.part"
  mv "$file.part" "$file"
  djpeg -scale 1/8 -outfile /dev/null "$file"
  shasum -a 256 "$file"
done

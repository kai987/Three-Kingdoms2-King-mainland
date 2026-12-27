#!/bin/bash
# Run from the repository root. Current checks also work in shallow clones.
set -euo pipefail
if (( $# > 1 )) || [[ $# == 1 && $1 != --original ]]; then
  echo "Usage: bash $0 [--original]" >&2
  exit 2
fi
base=docs/verification/map-400-forts
for dir in "$base" "$base-axis" "$base-towns"; do
  shasum -a 256 -c "$dir/SHA256SUMS"
  node "$dir/audit.cjs" | cmp - "$dir/checks.txt"
  echo "$dir: 3/3"
done

if [[ ${1:-} == --original ]]; then
  revision=50faa8db0ff4804036ffca89557d517d3c622bd0
  while read -r expected file; do
    actual=$(git show "$revision:$file" | shasum -a 256)
    [[ ${actual%% *} == "$expected" ]] || { echo "Hash mismatch: $file" >&2; exit 1; }
    echo "$revision:$file: OK"
  done < "$base/reference.sha256"
fi

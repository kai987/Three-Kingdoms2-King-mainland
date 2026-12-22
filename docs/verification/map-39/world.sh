#!/bin/bash
# Standalone extra diagnostic beyond the Map 3.8 suite. Return the actual test
# status even for a reproduced pre-existing failure.
set -euo pipefail
b=build/m39
prior="$b/prior"
mkdir -p "$prior"
git archive 6d0b8d6c869972f43fb7bdb94971be1e8312a1c4 source 'game/*.js' game/index.html game/data game/config \
  game/map-source/road-relief.zlib tests/test_remake_world_chart.cjs docs/verification/peninsula-atlas/forks.json | tar -x -C "$prior"
old=0; new=0
(cd "$prior" && node tests/test_remake_world_chart.cjs) >"$b/base-world.log" 2>&1 || old=$?
node tests/test_remake_world_chart.cjs >"$b/new-world.log" 2>&1 || new=$?
echo "world chart exit codes, control $old current $new"
for file in "$b/base-world.log" "$b/new-world.log"; do
  sed -E 's|.*/tests/|    at tests/|' "$file" | head -n 9
done
exit "$new"

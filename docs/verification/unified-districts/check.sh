#!/bin/sh
set -eu
export LC_ALL=C
for file in game/*.js; do node --check "$file"; done
echo "Syntax OK $(ls -1 game/*.js | wc -l | tr -d ' ')"
for file in tests/test_remake_*.cjs; do
  echo "$file"
  node "$file"
done
echo "Tests OK $(ls -1 tests/test_remake_*.cjs | wc -l | tr -d ' ')"

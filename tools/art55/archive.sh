#!/usr/bin/env bash
# Preserve every generated sheet, including failed attempts, on the evidence branch.
set -euo pipefail
parent=$(git rev-parse refs/remotes/origin/codex/art-review-31-validation-archives)
mkdir -p build/art55/replay
(
 export GIT_INDEX_FILE="$PWD/build/art55/evidence.index"
 git read-tree "$parent"
 for file in build/art55/raw/*.{json,png}; do
   obj=$(git hash-object -w "$file")
   git update-index --add --cacheinfo 100644 "$obj" "${file#build/}"
 done
 git diff --cached --check "$parent"
 tree=$(git write-tree)
 git commit-tree "$tree" -p "$parent" -m 'Archive officer likeness review artwork and per-sheet prompts' >build/art55/proof-commit
)
commit=$(cat build/art55/proof-commit)
(cd build && shasum -a 256 art55/raw/*.{json,png}) > docs/verification/art55/inputs.sha256
git archive "$commit" art55/raw | tar -x -C build/art55/replay
(cd build/art55/replay && shasum -a 256 -c ../../../docs/verification/art55/inputs.sha256 >../inputs-check.log)
echo "$commit"

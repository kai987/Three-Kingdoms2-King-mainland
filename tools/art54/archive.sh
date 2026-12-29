#!/usr/bin/env bash
# Preserve every generated sheet, including failed attempts, on the evidence branch.
set -euo pipefail
parent=$(git rev-parse refs/remotes/origin/codex/art-review-31-validation-archives)
mkdir -p build/art54/replay
(
 export GIT_INDEX_FILE="$PWD/build/art54/evidence.index"
 git read-tree "$parent"
 for file in build/art54/raw/*.{json,png}; do
   obj=$(git hash-object -w "$file")
   git update-index --add --cacheinfo 100644 "$obj" "${file#build/}"
 done
 git diff --cached --check "$parent"
 tree=$(git write-tree)
 git commit-tree "$tree" -p "$parent" -m 'Archive historical oil officer portrait masters and per-sheet prompts' >build/art54/proof-commit
)
commit=$(cat build/art54/proof-commit)
(cd build && shasum -a 256 art54/raw/*.{json,png}) > docs/verification/art54/inputs.sha256
git archive "$commit" art54/raw | tar -x -C build/art54/replay
(cd build/art54/replay && shasum -a 256 -c ../../../docs/verification/art54/inputs.sha256 >../inputs-check.log)
echo "$commit"

#!/usr/bin/env bash
# Preserve every generated sheet, including failed attempts, on the evidence branch.
set -euo pipefail
parent=$(git rev-parse refs/remotes/origin/codex/art-review-31-validation-archives)
mkdir -p build/art56/replay
(
 export GIT_INDEX_FILE="$PWD/build/art56/evidence.index"
 git read-tree "$parent"
 for file in build/art56/raw/*.{json,png}; do
   obj=$(git hash-object -w "$file")
   git update-index --add --cacheinfo 100644 "$obj" "${file#build/}"
 done
 git diff --cached --check "$parent"
 tree=$(git write-tree)
 git commit-tree "$tree" -p "$parent" -m 'Archive civilian and mixed family oil portrait masters and per-sheet prompts' >build/art56/proof-commit
)
commit=$(cat build/art56/proof-commit)
(cd build && shasum -a 256 art56/raw/*.{json,png}) > docs/verification/art56/inputs.sha256
git archive "$commit" art56/raw | tar -x -C build/art56/replay
(cd build/art56/replay && shasum -a 256 -c ../../../docs/verification/art56/inputs.sha256 >../inputs-check.log)
echo "$commit"

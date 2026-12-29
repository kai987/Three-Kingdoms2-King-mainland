#!/usr/bin/env bash
# Record full originals and the prompts for every revision on the art branch.
set -euo pipefail
parent=$(git rev-parse refs/remotes/origin/codex/art-review-31-validation-archives)
mkdir -p build/art53/replay
(
 export GIT_INDEX_FILE="$PWD/build/art53/validation.index"
 git read-tree "$parent"
 for file in build/art53/input/*.{json,png}; do
   obj=$(git hash-object -w "$file")
   git update-index --add --cacheinfo 100644 "$obj" "${file#build/}"
 done
 git diff --cached --check "$parent"
 tree=$(git write-tree)
 git commit-tree "$tree" -p "$parent" -m 'Archive seven inpainted silk underpaintings and original restoration prompts' >build/art53/proof-commit
)
commit=$(cat build/art53/proof-commit)
(cd build && shasum -a 256 art53/input/*.{json,png}) > docs/verification/art53/inputs.sha256
git archive "$commit" art52/input art53/input | tar -x -C build/art53/replay
(cd build/art53/replay && shasum -a 256 -c ../../../docs/verification/art53/inputs.sha256 >../inputs-check.log)
echo "$commit"

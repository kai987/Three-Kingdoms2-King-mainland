#!/usr/bin/env bash
# Place sources on the verification-only branch without switching the main tree.
set -euo pipefail
parent=$(git rev-parse refs/remotes/origin/codex/art-review-31-validation-archives)
mkdir -p build/art46/replay
docs=docs/verification/art46
(
 export GIT_INDEX_FILE="$PWD/build/art46/validation.index"
 git read-tree "$parent"
 for file in build/art46/input/*.{json,png} build/art46/ref/*.png;do
  obj=$(git hash-object -w "$file")
  git update-index --add --cacheinfo 100644 "$obj" "${file#build/}"
 done
 git diff --cached --check "$parent"
 tree=$(git write-tree)
 git commit-tree "$tree" -p "$parent" -m 'Archive individual ruler oil paintings, cover references and rejected trials' >build/art46/proof-commit
)
commit=$(cat build/art46/proof-commit)
(cd build && shasum -a 256 art46/input/*.{json,png} art46/ref/*.png art40/input/ornament.png art40/input/support-1.png) > "$docs/inputs.sha256"
git archive "$commit" art46/input art46/ref art40/input/ornament.png art40/input/support-1.png |tar -x -C build/art46/replay
(cd build/art46/replay && shasum -a 256 -c ../../../"$docs"/inputs.sha256 >../inputs-check.log)
echo "$commit"

#!/usr/bin/env bash
# Place sources on the verification-only branch without switching the main tree.
set -euo pipefail
parent=$(git rev-parse refs/remotes/origin/codex/art-review-31-validation-archives)
mkdir -p build/art47/replay
docs=docs/verification/art47
common=(art40/input/{ornament,support-0,support-1,support-emperor,mounts,base-20,base-154,base-155,base-163,base-188,ganlu,record-007}.png art40/input/{ganlu,record-007}.json)
(
 export GIT_INDEX_FILE="$PWD/build/art47/validation.index"
 git read-tree "$parent"
 for file in build/art47/input/*.{json,png} build/art47/ref/*.png;do
  obj=$(git hash-object -w "$file")
  git update-index --add --cacheinfo 100644 "$obj" "${file#build/}"
 done
 git diff --cached --check "$parent"
 tree=$(git write-tree)
 git commit-tree "$tree" -p "$parent" -m 'Archive repaintings, study cap, bead strings and scene references for cover corrections' >build/art47/proof-commit
)
commit=$(cat build/art47/proof-commit)
(cd build && shasum -a 256 art47/input/*.{json,png} art47/ref/*.png "${common[@]}") > "$docs/inputs.sha256"
git archive "$commit" art47/input art47/ref "${common[@]}" |tar -x -C build/art47/replay
(cd build/art47/replay && shasum -a 256 -c ../../../"$docs"/inputs.sha256 >../inputs-check.log)
echo "$commit"

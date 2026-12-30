#!/usr/bin/env bash
# Reconstruct all published results in a clean checkout at the delivery revision.
set -euo pipefail
source tools/map-502/env.sh
d=docs/verification/art56
b=build/art56
test ! -e "$b/scores" || { echo 'Use a clean checkout to avoid cached scores.'; exit 1; }
mkdir -p "$b/replay"
git archive "$(cat "$d/archive.txt")" art56/raw | tar -x -C "$b/replay"
(cd "$b/replay" && shasum -a 256 -c "../../../$d/inputs.sha256" > ../inputs-check.log)
ln -s replay/art56/raw "$b/raw"
node tools/art56/plan.cjs
shasum -a 256 -c "$d/reference.sha256"
python3 -B tools/art56/evaluate.py
python3 -B tools/art56/frame.py
python3 -B tools/art56/compare.py
python3 -B tools/art56/family.py
python3 -B tools/art56/exposure.py
python3 -B tools/art56/backgrounds.py
node tools/art56/edition.cjs --replay
shasum -a 256 -c "$d/SHA256SUMS" > "$b/verification.log"

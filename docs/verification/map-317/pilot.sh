#!/bin/bash
# Called only by replay.sh in an isolated checkout, after baseline capture.
set -euo pipefail
b=build/m317
d=docs/verification/map-317
scratch=$(mktemp -d "$PWD/$b/survey.XXXXXX")
mkdir -p "$b/pilot" "$b/pre279" "$scratch"/{game,tests,build/m317,docs/verification/map-317}
for file in "$PWD"/game/*; do
  if [[ "${file##*/}" != map-chronology.js ]]; then ln -s "$file" "$scratch/game/"; fi
done
cp game/map-chronology.js "$scratch/game/"
cp tests/test_remake_map_chronology.cjs "$scratch/tests/"
cp "$d/atlas.cjs" "$scratch/$d/"
ln -s "$PWD/$b/native" "$scratch/$b/native"
(cd "$scratch" && patch -p0 < "$OLDPWD/$d/pre279.patch")
cp "$scratch/game/map-chronology.js" "$b/pre279/"
cp build/web/map-{fort-sites,chronology}.js "$scratch/"
trap 'cp "$scratch"/map-{fort-sites,chronology}.js build/web/' EXIT
cp "$b/pre279/map-chronology.js" build/web/
node "$scratch/tests/test_remake_map_chronology.cjs" --bridges >"$b/pre279/routes.tsv"
node "$scratch/$d/atlas.cjs"
cp "$scratch/$b/epochs.tsv" "$b/pre279/"
PYTHONPATH=game python3 -B "$d/fit.py" >"$b/fit.log"
cmp "$b/fit.log" "$d/fit.txt"
for variant in pilot pre279; do
  PYTHONPATH=game python3 -B - "$scratch/game" "$variant" >"$b/$variant/map-fort-sites.js" <<'PY'
import sys
from pathlib import Path
import build_fort_sites as f
f.GAME=Path(sys.argv[1])
if sys.argv[2]=='pilot':
    del f.LIMITS['yulin']
print(f.build(),end='')
PY
  cp "$b/$variant/map-fort-sites.js" build/web/
  node "$d/scan.cjs" current
  python3 -B "$d/measure.py" >"$b/$variant/measure.log"
  python3 -B "$d/audit.py" >>"$b/$variant/measure.log"
  python3 -B "$d/bridges.py" >"$b/verified.json"
  cp "$b"/{current/mainland279-11-*.json,results.tsv,audit.tsv,verified.json} "$b/$variant/"
  shasum -a 256 -c "$d/$variant.sha256"
done

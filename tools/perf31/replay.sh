#!/bin/bash
# Run from the repository root with the native marching core already built.
set -euo pipefail
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust PYTHONDONTWRITEBYTECODE=1
D=docs/verification/perf31
B=${1:-build/perf31-replay}
jobs=${2:-8}
export PERF31_RAW="$B/raw"
ref=$(python3 -c 'import json; print(json.load(open("docs/verification/perf31/plan.json"))["baseline"])')
if [ -e "$B" ]; then
  echo "Choose a fresh output directory to keep the original evidence." >&2
  exit 1
fi
mkdir -p "$B"/{base,common,initial,revision}/build
git archive "$ref" source | tar -x -C "$B/base"
cp -R "$B/base/source" "$B/common"
cp -R source "$B/revision/"
patch -p1 -d "$B/revision" <tools/perf31/revision.patch
cp -R "$B/revision/source" "$B/initial/"
patch -p1 -d "$B/initial" <tools/perf31/initial.patch
for arm in base common initial revision; do
  ln -s "$PWD/game" "$B/$arm/game"
  ln -s "$PWD/build/march-core" "$B/$arm/build/march-core"
done
# Reproduce the failed panel separately. Only the corrected panel enters the gates.
cp source/remake/households.py "$B/common/source/remake/"
run(){
  PYTHONPATH="$1" python3 tools/perf31/run.py "$2" "$3" "$jobs" >"$B/$2-$3.log" 2>&1
}
run "$B/base/source" base observer
if ! run "$B/base/source" base panel; then
  echo "Retaining interrupted samples for the prefix check."
fi
mkdir -p "$B/stopped/base"
mv "$B/raw/base/panel" "$B/stopped/base/"
mv "$B/base-panel.log" "$B/stopped/base/"
python3 - "$B/stopped/base/panel" "$D/stopped/base/panel" <<'PY'
from pathlib import Path
import gzip, sys
new,old = map(Path,sys.argv[1:])
files = list(old.rglob('*.json.gz'))
assert len(files) == len(list(new.rglob('*.json.gz'))) == 60
for f in files:
    assert gzip.decompress(f.read_bytes()) == gzip.decompress((new/f.relative_to(old)).read_bytes())
PY
run "$B/common/source" base panel
run "$B/initial/source" adaptive observer
run "$B/initial/source" adaptive panel
run "$B/revision/source" revision observer
run "$B/revision/source" revision panel
run source connected observer
run source connected panel
python3 tools/perf31/report.py "$B/result"
for f in {,initial/,revision/}summary.json {,initial/,revision/}{observer,panel}-{local,runs,pairs}.csv {,initial/,revision/}panel-replays.csv; do
  cmp "$D/$f" "$B/result/$f"
done
python3 tools/perf31/speed.py "$B/base/source" "$B/speed.json"
python3 tools/perf31/parity.py "$B/base/source" "$B/parity.json"

#!/bin/bash
# Isolate output and engine snapshots. Never overwrite original observations.
set -euo pipefail
root=$PWD
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
d=docs/verification/grain65
t=tools/grain65
out=$(mktemp -d)
echo "Isolated replay in $out"
mkdir -p "$out/$d" "$out/tools"
cp "$d/plan.json" "$out/$d/"
cp -R "$t" "$out/tools/"
ln -s "$root/tools/trade63" "$out/tools/trade63"
for name in kin54 tax-long trade63; do
    ln -s "$root/docs/verification/$name" "$out/docs/verification/$name"
done
for name in build game gis crates; do
    ln -s "$root/$name" "$out/$name"
done
cp -R source "$out/"
cd "$out"
export PYTHONPATH="$out/source:${PYTHONPATH:-}"
base=$(python3 -c 'import json;print(json.load(open("docs/verification/grain65/plan.json"))["base"])')
mv source final
git -C "$root" archive "$base" source | tar -xf -
python3 "$t/run.py" aid 3 210-11 209-06 201-05
mv source baseline
cp -R final source
patch -p1 < "$root/$d/pilot.patch"
python3 "$t/run.py" pilot 6 210-11 201-05 209-06
mv source pilot
mv final source
python3 "$t/run.py" candidate "${WORKERS:-9}"
python3 "$t/report.py" --write
python3 "$t/trace.py" 209-06 2026 yinping tianshui > "$d/trace-209-06_2026.json"
python3 "$t/trace.py" 219-07 20810 yinping > "$d/trace-219-07_20810.json"
python3 - "$root/$d" <<'PY'
import gzip, json, sys
from pathlib import Path
root = Path(sys.argv[1])
for arm in ('candidate', 'aid', 'pilot'):
    for path in (root/arm).glob('*.gz'):
        a,b=[json.load(gzip.open(item)) for item in (path, Path('docs/verification/grain65')/arm/path.name)]
        assert a.get('save')==b.get('save') and a['status']==b['status'],path
        for left,right in zip(a['rows'],b['rows'],strict=True):
            left.pop('cpu')
            right.pop('cpu')
            assert left==right,path
print('All replayed economic rows and completed save digests match.')
PY

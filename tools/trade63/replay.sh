#!/bin/bash
# Run from the repository root in a separate, clean checkout.
# Never replace archived observations in the working tree.
set -euo pipefail
root=$PWD
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
d=docs/verification/trade63
t=tools/trade63
base=$(python3 -c 'from runpy import run_path;print(run_path("tools/trade63/run.py")["PLAN"]["baseline"])')
export PYTHONPATH="$PWD/source:${PYTHONPATH:-}"
temp=$(mktemp -d)
echo "Replay and receipts: $temp"
for arm in control candidate aid; do
    mkdir -p "$temp/$arm/$d"
    mkdir -p "$temp/$arm/$t"
    cp "$d/plan.json" "$temp/$arm/$d/"
    cp "$t/"*.py "$temp/$arm/$t/"
    for name in kin54 tax-long; do
        ln -s "$PWD/docs/verification/$name" "$temp/$arm/docs/verification/$name"
    done
    for name in build game gis crates; do
        ln -s "$PWD/$name" "$temp/$arm/$name"
    done
done
git archive "$base" source | tar -xf - -C "$temp/control"
cp -R source "$temp/candidate/"
cp -R source "$temp/aid/"
(cd "$temp/candidate" && patch -R -p1 < "$root/$d/relief.patch")
cd "$temp/control"
export PYTHONPATH="$PWD/source:$PYTHONPATH"
python3 "$t/run.py" control "${WORKERS:-8}"
mkdir -p "$d/interrupted"
python3 - <<'PY'
import gzip,json,pathlib
d=pathlib.Path('docs/verification/trade63')
for f in (d/'control').glob('*.gz'):
    if json.load(gzip.open(f))['status']=='failed':
        f.rename(d/'interrupted'/f.name)
PY
patch -p1 < "$root/$d/control.patch"
python3 "$t/run.py" control "${WORKERS:-8}"
cd "$temp/candidate"
export PYTHONPATH="$PWD/source:$PYTHONPATH"
python3 "$t/survey.py" 2
python3 "$t/run.py" candidate "${WORKERS:-8}"
cd "$temp/aid"
export PYTHONPATH="$PWD/source:$PYTHONPATH"
python3 "$t/run.py" aid "${WORKERS:-7}"
cp -R "$temp/control/$d/control" "$temp/control/$d/interrupted" "$temp/candidate/$d/candidate" "$temp/candidate/$d/survey.json" "$d/"
python3 "$t/report.py"

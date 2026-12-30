#!/bin/bash
# Use a fresh directory. Never rewrite the measured runs.
set -euo pipefail
export TURN32_STORAGE=0 PYTHONDONTWRITEBYTECODE=1 MARCH_CORE_BACKEND=rust PYTHONHASHSEED=0
D=docs/verification/turn32
B=${1:-build/turn32-replay}
workers=${2:-6}
test ! -e "$B" || { echo 'Choose a new replay directory.' >&2; exit 1; }
ref=$(python3 -c 'import json; print(json.load(open("docs/verification/turn32/plan.json"))["base"])')
mkdir -p "$B"/{baseline,pilot,grants,tight,medium-run}/build
git archive "$ref" source | tar -xf - -C "$B/baseline"
for version in baseline pilot grants tight medium-run; do
    src="$B/$version"
    ln -s "$PWD/game" "$src/game"
    ln -s "$PWD/build/march-core" "$src/build/march-core"
    if [[ "$version" == baseline ]]; then continue; fi
    if [[ "$version" == grants || "$version" == pilot ]]; then
        cp -R "$B/baseline/source" "$src/"
        cp source/remake/{campaign,civic_affairs,fiscal,local_finance}.py "$src/source/remake/"
    else
        cp -R source "$src/"
    fi
    patch -s -p1 -d "$src" < "$D/variants/initial-storage.patch"
    if test -f "$D/variants/$version.patch"; then
        patch -s -p1 -d "$src" < "$D/variants/$version.patch"
    fi
done
if [[ ${PREPARE_ONLY:-0} == 1 ]]; then exit 0; fi
for arm in before optimized pilot grants tight medium-run; do
    export LOCAL_FINANCE=1 PYTHONPATH="$B/$arm/source"
    case "$arm" in
        before) export LOCAL_FINANCE=0 PYTHONPATH="$B/baseline/source" ;;
        optimized) export LOCAL_FINANCE=0 PYTHONPATH=source ;;
    esac
    python3 -B tools/turn32/replay.py "$B/raw/$arm" "$workers"
done
export PYTHONPATH=source LOCAL_FINANCE=0
TURN32_SOURCE="$B/tight/source" python3 -B tools/turn32/storage.py "$B/baseline/source" "$B/raw/storage" "$workers"
python3 -B tools/turn32/storage.py "$B/baseline/source" "$B/revised" "$workers" --trial-only
mv "$B/revised/tight" "$B/raw/storage/revised"
python3 -B tools/turn32/report.py "$B/raw" > "$B/results.json"
cmp "$D/results.json" "$B/results.json"
python3 -B tools/perf31/parity.py "$B/baseline/source" "$B/parity.json"
cmp "$D/parity.json" "$B/parity.json"
python3 -B tools/turn32/speed.py "$B/baseline/source" "$B/speed.json"

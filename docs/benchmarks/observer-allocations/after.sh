#!/bin/sh
set -eu
base=$1
control=$2
candidate=$3
other=$4
here=docs/benchmarks/observer-allocations
count=$(PYTHONPATH="$here" python3 -B - <<'PY'
from analyze import gates, windows
passed = gates().get('confirm',{}).get('passed',False)
print(100 if passed and all(r['passed'] for r in windows().values()) else 20)
PY
)
sh "$here/recovery.sh" "$base" "$control" "$candidate"
sh "$here/memory.sh" "$base" "$control" "$candidate" "$other" "$count"
python3 -B "$here/analyze.py" > "$here/results.json"

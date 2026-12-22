# Run from repository root with both revisions, elevation and basin caches installed.
set -eu
d=docs/verification/map-34
PYTHONPATH=build/m34/base-tree/game:build/m34/lib python3 -B "$d/audit.py" before
PYTHONPATH=game:build/m34/lib python3 -B "$d/audit.py" after
PYTHONPATH=game python3 -B "$d/compare.py" >build/m34/waters.json
python3 -B "$d/review.py"
for f in waters.json before.jsonl after.jsonl before-contacts.jsonl after-contacts.jsonl before-retrace.json after-retrace.json; do
  diff "$d/$f" "build/m34/$f"
done

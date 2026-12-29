#!/usr/bin/env bash
# Run in a clean build/art55 directory containing only the extracted raw/ archive.
set -euo pipefail
source tools/map-502/env.sh
swiftc -O tools/art37/head.swift -o build/art55/head
python3 -B tools/art55/scan.py
python3 -B tools/art55/family.py
node tools/art55/plan.cjs
node tools/art55/faces.cjs
python3 -B tools/art55/evaluate.py
node tools/art55/fit.cjs
python3 -B tools/art55/evaluate.py
python3 -B tools/art55/pick.py --verify
node tools/art55/edition.cjs
node tools/art55/replay.cjs
node tools/art55/report.cjs

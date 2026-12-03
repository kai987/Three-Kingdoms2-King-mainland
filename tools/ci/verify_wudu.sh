#!/usr/bin/env bash
set -euo pipefail
archive=$(cd "$1" && pwd)
parent=$(cd "$2" && pwd)
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=source:tools/economy-balance
(cd "$archive" && shasum -a 256 -c --quiet SHA256SUMS)
(cd "$parent" && shasum -a 256 -c --quiet SHA256SUMS)
cmp docs/wudu-grain-v3099/protocol.json "$archive/summary/docs/protocol.json"
python3 -B tools/economy-balance/run_v3055_evidence_tests.py
python3 -B tools/economy-balance/v3099_results.py "$archive/raw" "$parent" "$out"
diff -ru "$archive/summary/data" "$out"

#!/bin/sh
# Run outside the browser latency measurement interval. Use matching Rust binaries
# and catalogs in both source trees. Send each arm to its own scratch directory.
set -eu
input=$1
out=$2
mkdir -p "$out"
export PYTHONPATH=source MARCH_CORE_BACKEND=rust PYTHONHASHSEED=0
"${PYTHON:-python3}" -B tools/campaign-checkpoints/compare-observer-years.py \
  "$input" --turns 720 > "$out/long.jsonl"
"${PYTHON:-python3}" -B tools/campaign-checkpoints/compare-observer-years.py \
  game/data/campaigns/184-02.json --turns 180 \
  --opening-options docs/benchmarks/experiments/observer-cold-opening.json > "$out/cold.jsonl"

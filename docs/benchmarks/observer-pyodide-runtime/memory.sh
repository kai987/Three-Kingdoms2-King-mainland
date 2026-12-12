#!/bin/sh
set -eu
base=$1
control=$2
candidate=$3
other=$4
count=$5
out=docs/benchmarks/observer-pyodide-runtime/raw
PYTHONPATH=source MARCH_CORE_BACKEND=python python3 -B - "$other" <<'PY'
import json
from pathlib import Path
import sys
from remake.campaign import Campaign, Catalog
game = Campaign(Catalog(Path('game/data/campaigns/184-02.json')),record_journal=False)
game.command('new', json.loads(Path('docs/benchmarks/experiments/observer-cold-opening.json').read_text()),0)
Path(sys.argv[1]).write_text(json.dumps(game.export_save(),ensure_ascii=False,separators=(',',':')))
PY
for arm in A B; do
  url=$control
  if [ "$arm" = B ]; then url=$candidate; fi
  echo "Memory $arm, $count turns"
  node tools/browser-tests/measure-supply-memory.mjs "$url" "$base/735.json" "$other" desktop "$count" > "$out/memory-$arm.json"
done

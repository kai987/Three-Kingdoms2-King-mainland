#!/bin/sh
set -eu
e=docs/benchmarks/observer-pymalloc
base=$1
other=$2
count=$(python3 -B - "$e" <<'PY'
import sys
sys.path.insert(0,sys.argv[1])
from bench import RAW,gate,windows
initial = gate('screen')['passed']
qualified = initial and gate('confirm')['passed'] and all(row['passed'] for row in windows().values())
print(100 if qualified else 20)
PY
)
PYTHONPATH=source MARCH_CORE_BACKEND=python python3 -B - "$other" <<'PY'
import json
from pathlib import Path
import sys
from remake.campaign import Campaign, Catalog
game = Campaign(Catalog(Path('game/data/campaigns/184-02.json')),record_journal=False)
game.command('new', json.loads(Path('docs/benchmarks/experiments/observer-cold-opening.json').read_text()),0)
Path(sys.argv[1]).write_text(json.dumps(game.export_save(),ensure_ascii=False,separators=(',',':')))
PY
for arm in A B C; do
  case $arm in
    A) port=18691 ;;
    B) port=18692 ;;
    C) port=18693 ;;
  esac
  url=http://127.0.0.1:$port/
  for device in desktop touch; do
    echo "Recovery $arm $device"
    node tools/browser-tests/smoke-supply-view.mjs "$url" "$base/735.json" "$device" > "$e/raw/recovery-$device-$arm.json"
  done
  echo "Memory $arm $count"
  node tools/browser-tests/measure-supply-memory.mjs "$url" "$base/735.json" "$other" desktop "$count" > "$e/raw/memory-$arm.json"
done

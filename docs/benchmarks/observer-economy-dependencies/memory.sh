#!/bin/sh
# One fixed run per build after the screen, confirmation, windows and recovery.
set -eu
base=$1
control=$2
candidate=$3
other=$4
out=docs/benchmarks/observer-economy-dependencies/raw
test ! -e "$other"
PYTHONPATH=source MARCH_CORE_BACKEND=python python3 -B - "$other" <<'PY'
import json
from pathlib import Path
import sys
from remake.campaign import Campaign, Catalog
game = Campaign(Catalog(Path('game/data/campaigns/184-02.json')),record_journal=False)
game.command('new', json.loads(Path('docs/benchmarks/experiments/observer-cold-opening.json').read_text()),0)
Path(sys.argv[1]).write_text(json.dumps(game.export_save(),ensure_ascii=False,separators=(',',':')))
PY
python3 -B - "$out" "$base/735.json" "$other" <<'PY'
from hashlib import sha256
import sys,json
from pathlib import Path
raw,large,other=map(Path,sys.argv[1:])
assert json.loads((raw.parent/'results.json').read_bytes())['latency_passed']
assert sha256(large.read_bytes()).hexdigest()==json.loads((raw/'736-A.json').read_bytes())['input']
assert sha256(other.read_bytes()).hexdigest()=='3597697ebd4763260e1579517628d0bea8d413495411f5d15385346ee356e0d9'
assert not any(raw.glob('memory-*.json'))
PY
selected=$(python3 -B -c 'import json,sys;print(json.load(open(sys.argv[1]))["selected"])' "$out/../results.json")
for arm in A "$selected"; do
  url=$control
  if [ "$arm" = "$selected" ]; then url=$candidate; fi
  echo "Memory $arm, 100 turns"
  node tools/browser-tests/measure-supply-memory.mjs "$url" "$base/735.json" "$other" desktop 100 --process-detail > "$out/memory-$arm.json"
done

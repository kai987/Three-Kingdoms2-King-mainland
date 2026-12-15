#!/bin/sh
# One fixed run per build before the separate timing runs.
set -eu
base=$1
other=$2
out=docs/benchmarks/observer-feasibility-62/raw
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
assert (raw.parent/'parity.json').is_file()
assert sha256(large.read_bytes()).hexdigest()==json.loads((raw/'736-H.json').read_bytes())['input']
assert sha256(other.read_bytes()).hexdigest()=='3597697ebd4763260e1579517628d0bea8d413495411f5d15385346ee356e0d9'
assert not any(raw.glob('memory-*.json'))
PY
for arm in H J; do
  case "$arm" in
    H) port=18920 ;;
        J) port=18921 ;;
      esac
  echo "Memory $arm, 100 turns"
  node tools/browser-tests/measure-supply-memory.mjs "http://127.0.0.1:$port/" "$base/735.json" "$other" desktop 100 --process-detail > "$out/memory-$arm.json"
done

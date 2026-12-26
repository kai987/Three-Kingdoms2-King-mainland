#!/bin/bash
# From the repository root with Node, the pinned browser-test packages and Chrome.
# Both compilers write to an isolated copy. No GIS or campaign source is edited.
set -euo pipefail
mkdir -p build/main-integration
tmp=$(mktemp -d build/main-integration/route.XXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
export NODE_PATH="$PWD/tools/browser-tests/node_modules${NODE_PATH:+:$NODE_PATH}"
mkdir -p "$tmp/game/config"
for f in game/*; do
  case "$f" in
    game/config) continue ;;
    game/build_map_bridges.cjs|game/build_route_geometry.cjs) cp "$f" "$tmp/game/" ;;
    *) ln -s "$PWD/$f" "$tmp/$f" ;;
  esac
done
for f in game/config/*; do
  if [[ "$f" != game/config/route-passages.json ]]; then ln -s "$PWD/$f" "$tmp/$f"; fi
done
git show 28f0af5d42aeedb773cec1df9fcb92247520fc0b:game/config/route-passages.json >"$tmp/original.json"
(cd "$tmp" && node game/build_route_geometry.cjs --output geometry.json && node game/build_map_bridges.cjs --passages)
cmp game/config/route-geometry.json "$tmp/geometry.json"
python3 - "$tmp" <<'PY'
import hashlib
import json
import sys
from pathlib import Path
tmp = Path(sys.argv[1])
before = json.loads((tmp / 'original.json').read_bytes())
after = json.loads((tmp / 'game/config/route-passages.json').read_bytes())
key = 'game/map-realms.js'
before['sources'][key] = hashlib.sha256(Path(key).read_bytes()).hexdigest()
assert len(before['crossings']) == 653 and len(before['control']) == 283
assert before == after
print('Geometry unchanged. 653 crossings, 283 control entries, zero missing or changed.')
PY
cmp "$tmp/game/config/route-passages.json" game/config/route-passages.json

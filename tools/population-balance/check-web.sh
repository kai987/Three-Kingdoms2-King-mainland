#!/bin/sh
set -eu
d=build/pop25
mkdir -p "$d"
for name in civil_staff library_status officer_choices officer_controls officer_selection order_confirm placement_ui strategy; do
  node "tests/test_remake_$name.cjs"
done
python3 game/build_campaigns.py --check
python3 game/build_web.py --output "$d/site"
python3 - <<'PY'
import sys,json
from pathlib import Path
sys.path.insert(0,'tools/family-ages')
from fixture import prepare
ss,key=prepare()
path=Path('build/pop25')
(path/'family.json').write_text(json.dumps(ss.export_save(compact=True),ensure_ascii=False,separators=(',',':')))
(path/'child.txt').write_text(key)
PY
python3 -m http.server 8978 --bind 127.0.0.1 --directory "$d/site" >"$d/server.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
sed -e 's@../browser-tests/@../../tools/browser-tests/@' -e 's@build/ages25@build/pop25@g' -e 's/8976/8978/g' -e 's/20000/60000/g' -e '/result.families=await/i\
  assert.match(await el("#strategy").textContent(),locale==="ja"?/自勢力の縁組は手動です/:/本勢力由你安排/);' tools/family-ages/browser.cjs > "$d/test.cjs"
node "$d/test.cjs"

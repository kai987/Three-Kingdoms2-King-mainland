#!/bin/bash
set -euo pipefail
b=build/m564
web=build/m559/atlas/web
nice -n 15 python3 -I -S -B game/build_web.py --output "$web" >"$b/bundle.log" 2>&1
for file in map-{gis,gis-data,chronology}.js app.js officer-paintings.js portraits.js court-rulers.js;do
 cmp "game/$file" "$web/$file"
done
# CSS URLs are made relative during packaging. All crop values must survive.
for file in portraits.css court.css style.css;do
 python3 - "$file" "$web" <<'PYCODE'
import sys
from pathlib import Path
name,web=sys.argv[1:]
published=(Path(web)/name).read_text()
for line in (Path('game')/name).read_text().splitlines():
    if 'data-face-' in line or 'data-mian' in line or 'sailing-direction' in line:
        assert line in published,line
PYCODE
done
for list in assets.tsv portraits.json;do
 python3 - "$list" "$web" <<'PY'
from pathlib import Path
import json, sys, csv, hashlib
file=Path('docs/verification/map-564')/sys.argv[1]
if file.suffix=='.json':
    assets=[(r['path'][1:],r['sha']) for r in json.loads(file.read_text())]
else:
    assets=[('assets/map-426/'+('' if s=='autumn' else s+'/')+k+'.webp',h)
            for s,k,_,h,_,_ in list(csv.reader(file.open(),delimiter='\t'))[1:]]
for path,sha in assets:
    assert hashlib.sha256((Path(sys.argv[2])/path).read_bytes()).hexdigest()==sha,path
print('packaged and verified',len(assets),file.name)
PY
done
nice -n 15 tools/browser-tests/node_modules/.bin/playwright test --config tools/map-559/playwright.config.mjs \
 -g 'World campaign toggles districts|Map 2.1 realm boundaries' --workers=1 >"$b/paired.log" 2>&1

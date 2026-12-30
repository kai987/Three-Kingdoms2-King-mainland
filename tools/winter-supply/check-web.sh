#!/bin/sh
set -eu
d=build/s27
mkdir -p "$d"
for name in civil_staff events library_status officer_choices officer_controls officer_selection order_confirm placement_ui strategy; do
  node "tests/test_remake_$name.cjs"
done
python3 game/build_campaigns.py --check
python3 game/build_web.py --output "$d/site"
python3 - <<'PYRUN'
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import subprocess
import threading

handler=functools.partial(SimpleHTTPRequestHandler, directory='build/s27/site')
with ThreadingHTTPServer(('127.0.0.1',0), handler) as server:
    thread=threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        subprocess.run(['node','tools/winter-supply/browser.cjs',str(server.server_port)],check=True)
    finally:
        server.shutdown()
        thread.join()
PYRUN
python3 - <<'PY'
import json
from pathlib import Path
from remake.session import CampaignSession
for language in ('zh-Hant','ja'):
    save=json.loads(Path(f'build/s27/{language}-winter.json').read_text())
    source=next(p for p in Path('game/data/campaigns').glob('*.json')
                if json.loads(p.read_text()).get('id')==save['scenario'])
    session=CampaignSession([source],record_journal=False)
    session.load_save(save,session.revision)
    rules=session.game.state.extension['operational_rules']
    assert rules['stage']==23 and rules['support'] is True and rules['winter_supply'] is True
    print(language, 'verified winter supply, stage 23')
PY

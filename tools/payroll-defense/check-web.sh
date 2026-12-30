#!/bin/sh
set -eu
d=build/pay26
mkdir -p "$d"
for name in civil_staff events library_status officer_choices officer_controls officer_selection order_confirm placement_ui strategy; do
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
path=Path('build/pay26')
(path/'family.json').write_text(json.dumps(ss.export_save(compact=True),ensure_ascii=False,separators=(',',':')))
PY
python3 - <<'PYRUN'
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import subprocess
import threading

handler=functools.partial(SimpleHTTPRequestHandler, directory='build/pay26/site')
with ThreadingHTTPServer(('127.0.0.1',0), handler) as server:
    thread=threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        subprocess.run(['node','tools/payroll-defense/browser.cjs',str(server.server_port)],check=True)
    finally:
        server.shutdown()
        thread.join()
PYRUN

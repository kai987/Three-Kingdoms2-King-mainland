#!/bin/sh
set -eu
d=build/s29
mkdir -p "$d"
for name in civil_staff dialogue events library_status officer_choices officer_controls officer_selection order_confirm placement_ui strategy; do
  node "tests/test_remake_$name.cjs"
done
python3 game/build_campaigns.py --check
python3 game/build_web.py --output "$d/site"
python3 - <<'PYRUN'
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import subprocess
import threading

handler=functools.partial(SimpleHTTPRequestHandler, directory='build/s29/site')
with ThreadingHTTPServer(('127.0.0.1',0), handler) as server:
    thread=threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        subprocess.run(['node','tools/family-changes/browser.cjs',str(server.server_port)],check=True)
    finally:
        server.shutdown()
        thread.join()
PYRUN

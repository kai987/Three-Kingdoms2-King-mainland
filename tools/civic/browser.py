"""Run desktop and touch checks against a local game/build_web.py build."""

import subprocess
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

handler = partial(SimpleHTTPRequestHandler, directory="build/civic/site")
ThreadingHTTPServer.request_queue_size = 128
with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        subprocess.run(
            ["node", "tools/civic/smoke.mjs", f"http://127.0.0.1:{server.server_port}/"], check=True
        )
    finally:
        server.shutdown()

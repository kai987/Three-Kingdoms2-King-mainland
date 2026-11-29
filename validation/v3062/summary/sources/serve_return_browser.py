"""Run the scoped Worker/UI acceptance against a built local Pages directory."""
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
from threading import Thread

repo, output = map(Path, sys.argv[1:])
handler = functools.partial(SimpleHTTPRequestHandler, directory=output / 'site')


class LocalSite(ThreadingHTTPServer):
    request_queue_size = 128


with LocalSite(('127.0.0.1', 0), handler) as server:
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        subprocess.run(['node', str(Path(__file__).with_name('check_node_browser.mjs')),
                        str(repo), str(output), f'http://127.0.0.1:{server.server_port}/'],
                       check=True, timeout=420)
    finally:
        server.shutdown()
        worker.join()

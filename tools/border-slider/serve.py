"""Serve only the isolated preview, the game's map-426 tiles and its tile loader."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

site=Path('build/border-slider/site').resolve()
source=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument('--port',type=int,default=18837)
args=parser.parse_args()
assert (site/'samples.bin').is_file() and (site/'menu.json').is_file()
(site/'assets').mkdir(exist_ok=True)
for src,dest in [(source/name,name) for name in ('index.html','style.css','curves.js','viewer.js')]+[
        (Path('game/map-landscape.js'),'map-landscape.js'),
        (Path('game/assets/map-426'),'assets/map-426')]:
    link=site/dest
    if link.is_symlink():
        link.unlink()
    link.symlink_to(src.resolve(strict=True))
server=ThreadingHTTPServer(('127.0.0.1',args.port),partial(SimpleHTTPRequestHandler,directory=str(site)))
print(f'http://127.0.0.1:{args.port}/',flush=True)
server.serve_forever()

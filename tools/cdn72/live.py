"""Compare the deployed Pages inventory, checked game files and one body per CDN group."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

site = Path(sys.argv[1])
url = 'https://kai987.github.io/Three-Kingdoms2-King-mainland/'
local = json.loads((site / 'runtime/build.json').read_bytes())
assert local['commit'] == sys.argv[2]


def get(address):
    return subprocess.check_output(['curl', '--fail', '--max-time', '55', '--retry', '3', '-sS', address])


def check(key, body, entry):
    assert len(body) == entry['bytes'] and hashlib.sha256(body).hexdigest() == entry['sha256'], key
    print('OK', key, len(body), flush=True)


remote = json.loads(get(url + 'runtime/build.json?v=' + local['commit']))
print('Deployed revision', remote['commit'], flush=True)
assert remote['commit'] == local['commit']
diff = [k for k in set(remote['files']) | set(local['files']) if remote['files'].get(k) != local['files'].get(k)]
print('Manifest', len(remote['files']), 'differences', sorted(diff), flush=True)
assert not diff
for key in ['index.html', 'map-cache-sw.js', 'map-navigation.js', 'map-landscape.js',
            'map-layers.js', 'map-terrain.js', 'paths.js', 'app.js', 'style.css',
            'assets/map-426/atlas1/winter/expanded.webp', 'runtime/art.json']:
    entry = remote['files'][key]
    raw = get(url + key + '?v=' + entry['sha256'][:16])
    check(key, raw, entry)
art = json.loads(raw)
assert art['origin'] == 'https://tk2-art-cdn-v1.kai987.workers.dev'
for group, stamp in art['groups'].items():
    keys = sorted(k for k in art['files'] if k.startswith('assets/' + group + '/'))
    for key in (keys[:1] if group != 'map-426' else [
            'assets/map-426/' + level + 'winter/eqc-6-2.webp' for level in ('d4/', 'd6/', 'mid/', 'd12/', '')]):
        check(key, get(art['origin'] + '/v1/' + stamp + '/' + key), art['files'][key])

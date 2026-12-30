"""Compare packaged survey, map scripts and styles with the reviewed sources."""
import json
from hashlib import sha256
from pathlib import Path

out = Path('build/m556/web')
manifest = json.loads((out/'runtime/build.json').read_text())
def check(key):
    expected=(Path('game')/key).read_bytes()
    if key.endswith('.css'):
        expected=expected.replace(b"url('/assets/", b"url('assets/").replace(b'url("/assets/',b'url("assets/')
    content=(out/key).read_bytes()
    checksum = sha256(content).hexdigest()
    assert content==expected and manifest['files'][key]['sha256']==checksum, key
    print(checksum,key)
for name in ['map-gis-data.js','map-survey.js','map-survey-view.js','map-realms.js','map-gis.js','map-ice.js',
             'map-ice-surfaces.js','map-landscape.js','court.css','style.css']:
    check(name)
html=(out/'index.html').read_text()
assert html.index('map-gis-data.js')<html.index('map-survey.js')<html.index('map-survey-view.js')<html.index('map-gis.js')
print('files',len(manifest['files']),'content SHA-256',manifest['content_sha256'])

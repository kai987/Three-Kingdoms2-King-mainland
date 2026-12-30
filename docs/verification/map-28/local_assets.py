"""Check local art responses and conditional requests on a running game/serve.py."""
from hashlib import sha256
from http.client import HTTPConnection
import json
from pathlib import Path
import sys

GAME = Path(__file__).resolve().parents[3]/'game'
names = ['', 'map-registration.js', 'app.js', 'map-realms.js', 'map-military.js', 'map-landscape.js', 'map-terrain.js', 'style.css']
names += ['assets/map-' + item + '.webp' for item in
          ('regions', 'fort-normal', 'fort-large', 'fort-giant', 'fort-outpost', 'summer')]
result = {}
for name in names:
    key = name or 'index.html'
    conn = HTTPConnection('127.0.0.1', int(sys.argv[1]), timeout=10)
    conn.request('GET', '/' + name)
    reply = conn.getresponse()
    raw = reply.read()
    tag = reply.getheader('ETag')
    assert reply.status == 200 and tag and raw == (GAME/key).read_bytes(), key
    conn.request('GET', '/' + name, headers={'If-None-Match': tag})
    cached = conn.getresponse()
    assert cached.status == 304 and not cached.read(), key
    result[key] = [reply.status, len(raw), sha256(raw).hexdigest(), cached.status]
    conn.close()

print(json.dumps(result, indent=2))

"""Independently check AWS object sizes and single-part ETags."""
from concurrent.futures import ThreadPoolExecutor
import subprocess
import hashlib
import json
from download import cache, base, manifest

def verify(key):
    name = key+'.tif'
    request = subprocess.check_output(['curl','-fsSLI','--retry','3',base+key+'/'+name]).decode()
    headers = {k.lower():v.strip().strip('"') for k,v in
               (ln.split(':',1) for ln in request.splitlines() if ':' in ln)}
    path=cache/name
    assert int(headers['content-length'])==path.stat().st_size
    tag=headers['etag']
    assert len(tag)==32 and tag==hashlib.md5(path.read_bytes(),usedforsecurity=False).hexdigest(),name
    return name, path.stat().st_size, tag

with ThreadPoolExecutor(max_workers=6) as pool:
    for row in pool.map(verify,json.loads(manifest.read_text())):
        print(*row)

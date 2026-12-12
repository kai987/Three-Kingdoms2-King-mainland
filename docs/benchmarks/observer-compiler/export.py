"""Rebuild the manifest for a disposable static site with a linked interpreter."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

def encode(obj):
    return (json.dumps(obj,ensure_ascii=False,separators=(',',':'))+'\n').encode()

def export(root, arm):
    assert arm in ('G','L','P')
    site=root/('site-'+arm)
    shutil.copytree(root/'site-A',site)
    path=site/'runtime/build.json'
    manifest=json.loads(path.read_bytes())
    for name in ['pyodide.asm.wasm','pyodide.asm.mjs']:
        asset='vendor/pyodide/'+name
        data=(root/arm/name).read_bytes()
        (site/asset).write_bytes(data)
        manifest['files'][asset]=dict(sha256=hashlib.sha256(data).hexdigest(),bytes=len(data))
    manifest['content_sha256']=hashlib.sha256(encode(manifest['files'])).hexdigest()
    path.write_bytes(encode(manifest))

if __name__=='__main__':
    export(Path(sys.argv[1]),sys.argv[2])

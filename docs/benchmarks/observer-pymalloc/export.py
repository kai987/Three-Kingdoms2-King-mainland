"""Make disposable benchmark exports from the verified stock web tree."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import zipfile


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, separators=(',',':'))+'\n').encode()


def set_pymalloc_metadata(src, target):
    # Retain Pyodide's relocatable sysconfig. Only the allocator setting changes.
    with zipfile.ZipFile(src) as source, zipfile.ZipFile(target, 'w') as dest:
        for info in source.infolist():
            data = source.read(info)
            if info.filename == '_sysconfigdata__emscripten_wasm32-emscripten.py':
                assert data.count(b'--without-pymalloc') == data.count(b"'WITH_PYMALLOC': 0") == 1
                data = data.replace(b'--without-pymalloc', b'--with-pymalloc')
                data = data.replace(b"'WITH_PYMALLOC': 0", b"'WITH_PYMALLOC': 1")
            dest.writestr(info,data)


def export(root, arm):
    assert arm in ('B','C')
    stock = root/'site-A'
    site = root/('site-'+arm)
    shutil.copytree(stock,site)
    target = site/'vendor/pyodide'
    for name in ['pyodide.asm.wasm','pyodide.asm.mjs']:
        shutil.copyfile(root/arm/name,target/name)
    if arm == 'C':
        set_pymalloc_metadata(stock/'vendor/pyodide/python_stdlib.zip',target/'python_stdlib.zip')
    path = site/'runtime/build.json'
    manifest = json.loads(path.read_bytes())
    for asset in target.iterdir():
        if asset.is_file():
            data = asset.read_bytes()
            manifest['files'][asset.relative_to(site).as_posix()] = dict(sha256=sha256(data).hexdigest(),bytes=len(data))
    manifest['content_sha256'] = sha256(encode(manifest['files'])).hexdigest()
    path.write_bytes(encode(manifest))


if __name__ == '__main__':
    export(Path(sys.argv[1]),sys.argv[2])

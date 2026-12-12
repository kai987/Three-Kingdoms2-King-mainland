"""Validate full static export inventories and the allocator-only build difference."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import zipfile


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inspect(root):
    libraries = root.parent/'pyodide-41/static-libraries/python-3.14.2'
    headers = libraries/'include/python3.14/pyconfig.h'
    assert headers.read_bytes() == (root/'B/pyconfig.h').read_bytes()
    assert headers.read_bytes().replace(b'/* #undef WITH_PYMALLOC */',b'#define WITH_PYMALLOC 1') == (root/'C/pyconfig.h').read_bytes()
    objects = [{f.relative_to(root/arm): digest(f) for f in (root/arm).rglob('*.o')} for arm in 'BC']
    assert objects[0].keys() == objects[1].keys()
    changed = sorted(str(f) for f,h in objects[0].items() if objects[1][f]!=h)
    tool = root.parent/'cython-pilot/emsdk/upstream/bin/llvm-ar'
    libraries = [libraries/'lib',root/'B',root/'C']
    members = [sorted(subprocess.check_output([tool,'t',k/'libpython3.14.a'],text=True).splitlines()) for k in libraries]
    assert members[0]==members[1]==members[2]
    results = dict(object_count=len(objects[0]),changed_objects=changed,archive_members=len(members[0]),
                   count_probe_sha256=digest(root/'count.so'))
    manifests = {}
    for arm in 'ABC':
        site=root/('site-'+arm)
        manifest=json.loads((site/'runtime/build.json').read_text())
        files=manifest['files']
        raw=(json.dumps(files,ensure_ascii=False,separators=(',',':'))+'\n').encode()
        assert sha256(raw).hexdigest()==manifest['content_sha256']
        manifests[arm]=files
        assert {p.relative_to(site).as_posix() for p in site.rglob('*') if p.is_file()} == set(files)|{'runtime/build.json'}
        for name,info in files.items():
            assert digest(site/name)==info['sha256'] and (site/name).stat().st_size==info['bytes']
        changed_assets=sorted(k for k in files if files[k]!=manifests['A'][k])
        allowable=['vendor/pyodide/pyodide.asm.mjs','vendor/pyodide/pyodide.asm.wasm']
        if arm=='C':
            allowable.append('vendor/pyodide/python_stdlib.zip')
        assert not set(changed_assets)-set(allowable)
        keys=[k for k in files if k.startswith('vendor/pyodide/') or k in
              ('browser-engine-worker.js','wasm/march_core.wasm','runtime/python.zip')]
        results[arm]=dict(game_commit=manifest['commit'],content=manifest['content_sha256'],
                          files=len(files),assets={k:files[k] for k in keys},changed=changed_assets,
                          node=(root/f'smoke-{arm}.log').read_text().splitlines())
        if arm!='A':
            results[arm]['config']=digest(root/arm/'pyconfig.h')
            results[arm]['libpython']=digest(root/arm/'libpython3.14.a')
    with (zipfile.ZipFile(root/'site-B/vendor/pyodide/python_stdlib.zip') as b,
          zipfile.ZipFile(root/'site-C/vendor/pyodide/python_stdlib.zip') as c):
        assert b.namelist()==c.namelist()
        for name in b.namelist():
            expected=b.read(name)
            if name=='_sysconfigdata__emscripten_wasm32-emscripten.py':
                expected=expected.replace(b'--without-pymalloc',b'--with-pymalloc').replace(b"'WITH_PYMALLOC': 0",b"'WITH_PYMALLOC': 1")
            assert c.read(name)==expected
    return results


if __name__=='__main__':
    print(json.dumps(inspect(Path(sys.argv[1])),indent=2))

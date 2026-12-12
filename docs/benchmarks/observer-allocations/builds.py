"""Record paired export identities and check the scope of the candidate."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

def scan(root):
    return {p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}

def build_identity(root):
    meta = {}
    files = {}
    packages = {}
    for arm, name in zip('AB', ('control', 'candidate')):
        build = json.loads((root / (name+'.json')).read_bytes())
        directory = root / ('site-'+arm)
        del build['output']
        checksums = files[arm] = scan(directory)
        with ZipFile(directory / 'runtime/python.zip') as src:
            packages[arm] = {p:sha256(src.read(p)).hexdigest() for p in src.namelist()}
        build['sha256'] = {k:v for k,v in checksums.items() if k in (
            'vendor/pyodide/pyodide.asm.wasm','wasm/march_core.wasm','runtime/python.zip',
            'runtime/engine-manifest.json','runtime/build.json','browser-engine-worker.js')}
        meta[arm] = build
    diff = lambda a,b: sorted(k for k in a.keys() | b.keys() if a.get(k)!=b.get(k))
    changed = diff(files['A'], files['B'])
    assert changed == ['runtime/build.json','runtime/engine-manifest.json','runtime/python.zip']
    modules = diff(packages['A'], packages['B'])
    expected = subprocess.check_output(['git','diff','--name-only',meta['A']['commit'],
                                         meta['B']['commit'],'--','source'],text=True).splitlines()
    assert modules == sorted(expected)
    return dict(builds=meta,changed_assets=changed,unchanged=len(files['A'])-len(changed),
                changed_modules=modules,
                diagnostic_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in
                                   [root/'sites.so',Path('build/pyodide-42/count.so')]})

if __name__ == '__main__':
    print(json.dumps(build_identity(Path(sys.argv[1])), indent=2))

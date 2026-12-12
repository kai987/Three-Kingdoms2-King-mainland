"""Check both complete exports and record which bytes differed."""
import hashlib
import json
from pathlib import Path
import sys

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(root):
    result = {}
    listings = []
    for name in ('control','candidate'):
        directory = root/name
        manifest = json.loads((directory/'runtime/build.json').read_text())
        files = manifest['files']
        paths = {p.relative_to(directory).as_posix() for p in directory.rglob('*') if p.is_file()}
        assert set(files) | {'runtime/build.json'} == paths
        for p, info in files.items():
            assert digest(directory/p) == info['sha256'], p
        listings.append(files)
        selected = [p for p in sorted(files) if p.startswith('vendor/pyodide/') or p in
                    ('runtime/python.zip','browser-engine-worker.js','wasm/march_core.wasm')]
        result[name] = dict(commit=manifest['commit'], content=manifest['content_sha256'],
                            files=len(paths), assets={p:files[p] for p in selected})
    a,b = listings
    assert a.keys() == b.keys()
    changed = sorted(k for k in a if a[k] != b[k])
    assert changed == ['browser-engine-worker.js','index.html','runtime/engine-manifest.json']
    worker = 'browser-engine-worker.js'
    html = (root/'control/index.html').read_text()
    assert html.count(a[worker]['sha256']) == 1
    assert html.replace(a[worker]['sha256'], b[worker]['sha256']) == (root/'candidate/index.html').read_text()
    baseline = (root/'control'/worker).read_text()
    assert baseline.replace('base).href}).then(value=>{runtimeReady',
                            "base).href,env:{PYTHONMALLOC:'mimalloc'}}).then(value=>{runtimeReady") == (root/'candidate'/worker).read_text()
    for name in ('control','candidate'):
        manifest = json.loads((root/name/'runtime/engine-manifest.json').read_text())
        assert manifest.pop('build_commit') == result[name]['commit']
        if name == 'control':
            engine = manifest
        else:
            assert engine == manifest
    result['differing_paths'] = changed + ['runtime/build.json']
    return result


if __name__ == '__main__':
    print(json.dumps(inspect(Path(sys.argv[1])),indent=2))

"""Verify every static file on the retained development revision against A."""
from pathlib import Path
import json
import subprocess
import sys
from builds import BASE, REFERENCE, changed, digest


def exported(site, commit):
    meta = json.loads((site/'runtime/build.json').read_text())
    assert meta['commit'] == commit
    files = {f.relative_to(site).as_posix():digest(f) for f in site.rglob('*') if f.is_file()}
    assert {k:v for k,v in files.items() if k != 'runtime/build.json'} == {
        k:row['sha256'] for k,row in meta['files'].items()}
    return files


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Keep assertions enabled')
    control, retained = map(Path,sys.argv[1:])
    commit = json.loads((retained/'runtime/build.json').read_text())['commit']
    subprocess.run(['git','diff','--exit-code',BASE,commit,'--',':!docs'],check=True)
    a = exported(control, REFERENCE)
    b = exported(retained, commit)
    changes = changed(a,b)
    assert changes == ['runtime/build.json','runtime/engine-manifest.json']
    first, second = [json.loads((p/'runtime/engine-manifest.json').read_text()) for p in (control,retained)]
    assert first.pop('build_commit') == REFERENCE and second.pop('build_commit') == commit and first == second
    print(json.dumps(dict(commit=commit,files=len(a),identity_only=changes,
                          wasm=b['wasm/march_core.wasm'],python=b['runtime/python.zip']),indent=2))

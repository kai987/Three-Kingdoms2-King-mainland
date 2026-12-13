"""Prove the technical revision actually exports the selected runtime."""
import json
from pathlib import Path
import subprocess
import sys

from study import HERE, REVS as REVISIONS, digest, changed, validated


def exported(site):
    manifest = json.loads((site/'runtime/build.json').read_bytes())
    actual = {f.relative_to(site).as_posix():digest(f) for f in site.rglob('*') if f.is_file()}
    assert {k:v for k,v in actual.items() if k!='runtime/build.json'}=={
        k:row['sha256'] for k,row in manifest['files'].items()}
    return manifest['commit'],actual


def selected():
    decision = json.loads((HERE/'results.json').read_bytes())
    if decision['latency_passed'] and json.loads((HERE/'memory.json').read_bytes())['passed']:
        return decision['selected']
    return 'A'


def verify(out):
    arm = selected()
    site,final = out/('site-'+arm),out/'site-final'
    rev,original = exported(site)
    commit,retained = exported(final)
    assert rev==REVISIONS[arm]
    subprocess.run(['git','diff','--exit-code',validated(arm),commit,'--',':!docs'],check=True)
    diff = changed(original,retained)
    assert diff==['runtime/build.json','runtime/engine-manifest.json']
    first,second = (json.loads((p/'runtime/engine-manifest.json').read_bytes()) for p in (site,final))
    assert first.pop('build_commit')==rev and second.pop('build_commit')==commit and first==second
    return dict(commit=commit,arm=arm,files=len(original),identity_only=diff,
                wasm=retained['wasm/march_core.wasm'],python=retained['runtime/python.zip'])


if __name__=='__main__':
    assert __debug__
    print(json.dumps(verify(Path(sys.argv[1])),indent=2))

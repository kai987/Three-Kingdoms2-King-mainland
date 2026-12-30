"""Verify the four static exports against the actual Git revisions and control input."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
import json
import subprocess
import sys

HERE=Path(__file__).resolve().parent
BASE='99fcb7fe85ff42c923fa13a13cb8e755cbe6e925'

REVISIONS = json.loads((HERE/'revisions.json').read_bytes())['builds']
PRIOR = HERE.parent / 'observer-supply-batches'
def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def changed(left,right):
    return sorted(k for k in left.keys()|right.keys() if left.get(k)!=right.get(k))


def identity(folder):
    entries,archives,exports={},{},{}
    for arm,revision in REVISIONS.items():
        site=folder/('site-'+arm)
        meta=json.loads((site/'runtime/build.json').read_bytes())
        assert meta['commit']==revision
        files=exports[arm]={f.relative_to(site).as_posix():digest(f) for f in site.rglob('*') if f.is_file()}
        assert {k:v for k,v in files.items() if k!='runtime/build.json'}=={k:v['sha256'] for k,v in meta['files'].items()}
        assert files['wasm/march_core.wasm']==json.loads((site/'wasm/manifest.json').read_text())['sha256']
        for k in ('wasm/march_core.wasm','wasm/manifest.json'):
            assert files[k]==sha256(subprocess.check_output(['git','show',revision+':game/'+k])).hexdigest()
        names=['runtime/python.zip','wasm/march_core.wasm','wasm/manifest.json','runtime/engine-manifest.json','runtime/build.json',
               'browser-engine-worker.js','march-abi.js','vendor/pyodide/pyodide.asm.wasm']
        with ZipFile(site/'runtime/python.zip') as z:
            archives[arm]={n:sha256(z.read(n)).hexdigest() for n in z.namelist()}
        entries[arm]=dict(commit=revision,count=len(files),content=meta['content_sha256'],
                          sha256={k:files[k] for k in names},pyodide=meta['pyodide_version'],
                          wasm_bytes=(site/'wasm/march_core.wasm').stat().st_size)
    subprocess.run(['git','diff','--exit-code',BASE,REVISIONS['A'],'--',':!docs'],check=True)
    prior=json.loads((PRIOR/'builds.json').read_bytes())['builds']
    for arm in 'AB':
        for k,v in entries[arm]['sha256'].items():
            if k=='runtime/engine-manifest.json':
                data=(folder/('site-'+arm)/k).read_bytes()
                assert json.loads(data)['build_commit']==REVISIONS[arm]
                v=sha256(data.replace(REVISIONS[arm].encode(),prior[arm]['commit'].encode())).hexdigest()
            if k!='runtime/build.json':
                assert prior[arm]['sha256'][k]==v, (arm,k)
    modules={}
    for arm in 'RFB':
        modules[arm]=changed(archives['A'],archives[arm])
        expected = subprocess.check_output(['git','diff','--name-only',REVISIONS['A'],
                                            REVISIONS[arm],'--','source/remake'],text=True)
        assert modules[arm]==expected.splitlines()
        assert changed(exports['A'],exports[arm])==[
            'runtime/build.json','runtime/engine-manifest.json','runtime/python.zip']
    assert sorted(set(modules['R'])|set(modules['F']))==modules['B']
    return dict(base=BASE,builds=entries,changed_modules=modules)


if __name__=='__main__':
    print(json.dumps(identity(Path(sys.argv[1])),indent=2))

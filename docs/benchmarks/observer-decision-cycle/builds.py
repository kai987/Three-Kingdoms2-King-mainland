"""Verify both static exports against the actual Git revisions and control input."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
import json
import subprocess
import sys

HERE=Path(__file__).resolve().parent
BASE='dcaa3c478194c74036a784d6a7f0b74b0eb1a816'
REFERENCE='6495c0b57fb66f5a1f42f95e3296dc7582b07336'
EXPERIMENT='2f934b06f52afbf52c6ac23a6ea5d6d8f948750c'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def changed(left,right):
    return sorted(k for k in left.keys()|right.keys() if left.get(k)!=right.get(k))


def identity(folder):
    entries,archives,exports={},{},{}
    for arm,revision in [('A',REFERENCE),('B',EXPERIMENT)]:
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
    subprocess.run(['git','diff','--exit-code',BASE,REFERENCE,'--',':!docs'],check=True)
    assert changed(archives['A'],archives['B'])==[
        'source/remake/ai_rally.py',
        'source/remake/army_ration_budget.py',
        'source/remake/faction_economy.py',
        'source/remake/logistics_rules.py',
        'source/remake/staging_supply.py',
        'source/remake/strategic_ai.py',
        'source/remake/transport_candidates.py',
        'source/remake/transport_demands.py',
        'source/remake/winter_forecast.py',
        'source/remake/winter_travel.py']
    changes=changed(exports['A'],exports['B'])
    assert changes==['runtime/build.json','runtime/engine-manifest.json','runtime/python.zip']
    prior=json.loads((HERE.parent/'observer-dated-routing/builds.json').read_text())['builds']['A']
    for k in ('runtime/python.zip','wasm/march_core.wasm','browser-engine-worker.js','vendor/pyodide/pyodide.asm.wasm'):
        assert entries['A']['sha256'][k]==prior['sha256'][k]
    return dict(base=BASE,builds=entries,changed_assets=changes,modules=changed(archives['A'],archives['B']))


if __name__=='__main__':
    print(json.dumps(identity(Path(sys.argv[1])),indent=2))

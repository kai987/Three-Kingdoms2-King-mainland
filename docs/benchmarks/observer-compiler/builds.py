"""Validate archive membership, intervention boundaries, asset hashes and training data."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess

root=Path('build/pyodide-42')
work=Path('build/pyodide-43')
here=Path(__file__).resolve().parent
llvm=Path('build/cython-pilot/emsdk/upstream/bin')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inspect():
    results={}
    stock=json.loads((root/'site-A/runtime/build.json').read_bytes())
    records=json.loads((work/'training.json').read_bytes())
    assert [(r['scenario'],r['seed']) for r in records]==[('mainland190-01',843001),('mainland208-10',843002)]
    for r in records:
        assert r['sha256']==digest(work/f"{r['seed']}.profraw")
        assert [x['turn'] for x in r['rows']]==list(range(1,13))
    for arm in 'ABLGP':
        site=root/('site-'+arm)
        manifest=json.loads((site/'runtime/build.json').read_bytes())
        files=manifest['files']
        assert files.keys()==stock['files'].keys()
        assert manifest['commit']==stock['commit']
        encoded=(json.dumps(files,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode()
        assert sha256(encoded).hexdigest()==manifest['content_sha256']
        changed=[k for k in files if files[k]!=stock['files'][k]]
        assert set(changed)<= {'vendor/pyodide/pyodide.asm.mjs','vendor/pyodide/pyodide.asm.wasm'}
        for name,entry in files.items():
            assert digest(site/name)==entry['sha256'] and (site/name).stat().st_size==entry['bytes']
        data=dict(commit=manifest['commit'],content=manifest['content_sha256'],files=len(files),
                  changed=changed,assets={k:files[k] for k in ('runtime/python.zip','wasm/march_core.wasm',
                  'browser-engine-worker.js','vendor/pyodide/pyodide.asm.wasm','vendor/pyodide/pyodide.asm.mjs')})
        if arm!='A':
            directory=root/arm
            lib=directory/'libpython3.14.a'
            members=Counter(subprocess.check_output([llvm/'llvm-ar','t',lib],text=True).splitlines())
            if arm=='B':
                original=members
            assert members==original
            assert digest(directory/'pyconfig.h')==digest(root/'B/pyconfig.h')
            objects=[p for p in directory.rglob('*.o') if p!=directory/'main.o']
            kinds=Counter(p.open('rb').read(4).hex() for p in objects)
            assert len(objects)==352
            magic = '4243c0de' if arm=='L' else '0061736d'
            assert kinds == {magic:352}
            data.update(archive=digest(lib),object_magic=kinds,config=digest(directory/'pyconfig.h'))
            if arm!='B':
                flags={'L':'-flto','G':'-fprofile-instr-generate','P':'-fprofile-instr-use='}
                log=(work/(arm+'.log')).read_text()
                commands=[s for s in log.splitlines() if s.split(' ',1)[0].endswith('/emcc')]
                assert len(commands)==352 and all(flags[arm] in s for s in commands)
                assert all(flag not in log for key,flag in flags.items() if key!=arm)
                assert not any('profile' in line and 'warning:' in line for line in log.splitlines())
                data.update(flag=flags[arm],compiled=len(commands))
        results[arm]=data
    results['profile']=dict(sha256=digest(work/'train.profdata'),ir=json.loads((work/'ir.json').read_text()),
                            summary=(work/'summary.txt').read_text().splitlines())
    return results


if __name__=='__main__':
    result=inspect()
    (here/'training.json').write_bytes((work/'training.json').read_bytes())
    (here/'train.profdata.gz').write_bytes(gzip.compress((work/'train.profdata').read_bytes(),compresslevel=9,mtime=0))
    print(json.dumps(result,indent=2))

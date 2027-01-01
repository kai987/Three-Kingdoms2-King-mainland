"""Record actual staged files. Build metadata may name a pre-commit HEAD."""
import hashlib
import json
from pathlib import Path

root=Path('build/engine80/pair')
entries={p:json.loads((root/p/'runtime/build.json').read_bytes())
         for p in ('control','phase2','phase3','first','new','ios') if (root/p).exists()}
base=entries['control']['files']
changed={k for d in entries.values() for k,row in d['files'].items() if row!=base.get(k)}
assert not any(k.startswith('assets/') for k in changed)
for name,value in entries.items():
    files=value.pop('files')
    assert base.keys()==files.keys()
    art={k:f for k,f in files.items() if k.startswith('assets/')}
    value['art_count']=len(art)
    value['art_sha256']=hashlib.sha256(json.dumps(art,sort_keys=True).encode()).hexdigest()
    value['files']={k:files[k] for k in sorted(changed)}
assert len({d['art_sha256'] for d in entries.values()})==1
print(json.dumps(entries,indent=1))

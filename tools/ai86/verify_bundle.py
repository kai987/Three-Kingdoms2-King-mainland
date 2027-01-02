"""Verify exactly which runtime sources and artwork the replay used."""
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

root = Path('build/ai86')
pair = root / 'pair'
delta = {}
with ZipFile(pair/'new/runtime/python.zip') as new, ZipFile(pair/'control/runtime/python.zip') as base:
    assert sorted(new.namelist()) == sorted(base.namelist())
    for name in sorted(new.namelist()):
        a, b = base.read(name), new.read(name)
        if a == b:
            continue
        assert name.startswith('source/remake/') and name.endswith('.py')
        assert Path(name).read_bytes() == b and (root/'base'/name).read_bytes() == a
        delta[name] = [sha256(a).hexdigest(), sha256(b).hexdigest()]
assert delta
print(json.dumps(delta, indent=1))

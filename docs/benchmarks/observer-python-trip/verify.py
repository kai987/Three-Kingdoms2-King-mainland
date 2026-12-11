"""Audit the checked-in transformation, compared turns and pre-registered gates."""
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
from freeze import HERE, ROOT, check, generate, read

e=HERE
check(e)
generated,identity=generate()
assert identity==read(e/'generation.json')
frozen=read(e/'freeze.json')
a,c=frozen['build'].values()
raw=subprocess.check_output(['git','show',c['commit']+':source/remake/trip_layout.py'],cwd=ROOT)
assert raw==generated and hashlib.sha256(raw).hexdigest()==frozen['module']
assert a['game_tree']==c['game_tree']
for k in a['assets'].keys()-{'runtime/python.zip','runtime/engine-manifest.json'}:
    assert a['assets'][k]==c['assets'][k]
spec=importlib.util.spec_from_file_location('prospective_gate',e.parent/'observer-prepared-cargo-evaluation/recompute.py')
gate=importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
for stage in ('screen','confirm'):
    if (e/(stage+'.json')).exists():
        assert gate.evaluate(e,stage)==read(e/(stage+'.json'))
        if stage=='confirm':assert read(e/'screen.json')['passed']
if (e/'windows-summary.json').exists():
    pages=orders=0
    for key in ('735','720','180','000'):
        a,c=[json.loads(gzip.decompress((e/f'window-{key}-{b}.json.gz').read_bytes())) for b in ('control','candidate')]
        assert all(a[k]==c[k] for k in ('views','replay','calls'))
        pages+=len(a['replay']['pages'])
        orders+=sum(r['order_entries'] for r in a['replay']['receipts']['rows'])
    assert pages==669 and orders==2100
print('Verified source generation, Python identity, cache behavior, short parity and all reached performance gates.')

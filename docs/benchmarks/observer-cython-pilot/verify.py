"""Verify the archived wheel, issued offers, actual turn result, and prospective gate."""
import hashlib
import importlib.util
import json
from pathlib import Path
import zipfile

here = Path(__file__).resolve().parent
def read(name):
    return json.loads((here/name).read_bytes())

spec = importlib.util.spec_from_file_location('browser_gate', here.parent/'observer-prepared-cargo-evaluation/recompute.py')
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
assert gate.evaluate(here, 'screen') == read('screen.json')
freeze = read('freeze.json')
ref, compiled = (read('short-'+build+'.json') for build in ('control','candidate'))
for key in ('replay','views','calls'):
    assert ref[key] == compiled[key], key
pages = compiled['replay']['pages']
assert len(pages) == 70 and sum(p['offers'] for p in pages) == 1910
assert compiled['replay']['receipts']['rows'][0]['order_entries'] == 107
assert all(compiled['calls'][n] for n in ('Pass.build','Network.__init__','Planner.__init__'))
assert read('fixtures-control.json')['fixtures'] == read('fixtures-candidate.json')['fixtures']
assert read('context-control.json')['context'] == read('context-candidate.json')['context']
wheel = here/freeze['wheel']
assert hashlib.sha256(wheel.read_bytes()).hexdigest() == freeze['wheel_sha256']
with zipfile.ZipFile(wheel) as archive:
    for name, file in compiled['identity']['modules'].items():
        member = name.replace('.','/')+'.cpython-314-wasm32-emscripten.so'
        assert file['file'] == '/tk2/source/'+member and file['entry'] == 'cython_function_or_method'
        assert hashlib.sha256(archive.read(member)).hexdigest() == file['sha256']
print('Wheel, execution identity, 70 ordered pages, 1910 offers, 107 orders/actions, RNG, save, full view, mutation checks and complete timing screen verified.')

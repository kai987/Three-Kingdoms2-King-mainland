"""Recompute the feasibility allowance, physical parity and reached performance gates."""
from pathlib import Path
import gzip
import hashlib
import importlib.util
import json
import zipfile

from budget import budget

here=Path(__file__).resolve().parent
def read(name):
    file=here/name
    if file.is_file():
        return json.loads(file.read_bytes())
    return json.loads(gzip.decompress((here/(name+'.gz')).read_bytes()))

spec=importlib.util.spec_from_file_location('turn_gate',here.parent/'observer-prepared-cargo-evaluation/recompute.py')
gate=importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
assert budget(here)==read('budget.json')
for stage in ('screen','confirm'):
    if (here/(stage+'.json')).exists():
        assert gate.evaluate(here,stage)==read(stage+'.json')
freeze=read('freeze.json')
for kind in ('functional','feasibility'):
    prefix='tk2_connected_trip' if kind=='functional' else 'tk2_trip_probe'
    wheel,=here.glob(prefix+'-*.whl')
    with zipfile.ZipFile(wheel) as archive:
        member,=[n for n in archive.namelist() if n.endswith('.so')]
        binary=archive.read(member)
        assert binary[:4]==b'\0asm'
        if kind=='functional':assert hashlib.sha256(wheel.read_bytes()).hexdigest()==freeze['kernel_wheel_sha256']
        else:assert hashlib.sha256(binary).hexdigest()==freeze['probe_sha256']
a,b=(read('short-'+build+'.json') for build in ('control','candidate'))
for key in ('views','replay','calls'):assert a[key]==b[key]
pages=a['replay']['pages']
assert len(pages)==70 and sum(row['offers'] for row in pages)==1910
assert a['replay']['receipts']['rows'][0]['order_entries']==107
for key in ('edges','fixtures'):
    assert read(key+'-control.json')[key]==read(key+'-candidate.json')[key]
assert read('precise-edges-control.json')['edges']==read('precise-edges-candidate.json')['edges']
assert read('coverage-candidate.json')['coverage']=={'native_trips':679,'native_projection':980,'miss':679,'hit':763}
trace=read('capture.json')['samples'][0]['probe']
assert len(trace)==679 and sum(len(stages) for _,stages,_ in trace)==2088
counts=read('detail.json')['samples']
for i,s in enumerate(counts):
    c=s['probe']
    assert c['calls']['outer_hits']==763 and c['inner']['uncached']==980
    assert sum(x['misses'] for x in c['groups'])==679
    assert c['inner'].get('project',0)==(980 if i==0 else 0)
if (here/'windows-summary.json').exists():
    orders=pages=0
    for sample in ('735','720','180','000'):
        a,b=[read(f'window-{sample}-{key}.json') for key in ('control','candidate')]
        for key in ('views','replay','calls'):assert a[key]==b[key]
        pages+=len(a['replay']['pages'])
        orders+=sum(v['order_entries'] for v in a['replay']['receipts']['rows'])
    assert (orders,pages)==(2100,669)
print('Verified feasibility inputs and budget, compiled artifacts, reached browser gates, physical cases and chronological July parity.')

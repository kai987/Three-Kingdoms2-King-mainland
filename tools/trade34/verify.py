"""Independently verify inputs, four live controls, trace, timings, both scorecards."""
from hashlib import sha256
from pathlib import Path
from report import PLAN, REF, ROOT, report
import json
import runpy
import sys

archive = Path(sys.argv[1])
raw = archive/'raw'
manifest = {str(Path(n).relative_to('docs/verification/grain33/archive')): h for h, n in
            (line.split('  ',1) for line in Path('docs/verification/grain33/archive.sha256').read_text().splitlines())}
base = list((raw/'base').rglob('*.json.gz'))
assert len(base) == PLAN['cases'] * len(PLAN['seeds'])
for file in base:
    suffix = str(file.relative_to(raw/'base'))
    paths = ('raw/retry/rotation/' + suffix, 'raw/rotation/' + suffix)
    assert next(manifest[p] for p in paths if p in manifest) == sha256(file.read_bytes()).hexdigest()


def check(folder, arm, case, seed):
    rel = Path(arm) / str(seed) / str(PLAN['stage']) / (case+'.json.gz')
    def read(parent):
        doc, stop = REF['read'](parent / rel, case, seed, PLAN['stage'], PLAN['turns'])
        assert not stop, stop
        for row in doc['rows']:
            row.pop('cpu')
            row.pop('deficits', None)
        return doc
    a, b = read(raw), read(archive/folder)
    assert a['save'] == b['save'] and a['rows'] == b['rows'], rel
    print('Matched all rows and ending save',rel)


for case, seed in PLAN['diagnostic']:
    check('controls', 'base', case, seed)
check('trace', 'budget', '209-06', 18402)
for filename in ('speed.json','speed-final.json'):
    speed = runpy.run_path('tools/trade34/speed.py')['compare'](json.loads((archive/filename).read_text()))
    print(filename, speed)
if '--controls' not in sys.argv:
    for name, replay in (('initial', None), ('results', archive/'correction')):
        computed = report(raw, replay)
        assert not computed['unpaired'] and not computed['stops']
        assert json.loads((ROOT/(name+'.json')).read_text()) == json.loads(json.dumps(computed))
        print(name, computed['pairs'], computed['metrics'], computed['failedGates'], computed['extraFail'])

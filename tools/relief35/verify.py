"""Recompute receipts, gates, stock corrections, negative pilots and timings from raw data."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys

import controls
import paired
import pilots
from report import ROOT, PLAN, VARIANTS, variant, selection, prev, ref
import diagnostics

archive = Path(sys.argv[1])
manifest = {path.split('/archive/')[1]: digest for digest,path in (
    line.split('  ',1) for line in (ROOT/'archive.sha256').read_text().splitlines())}
paths = {str(path.relative_to(archive)) for path in archive.rglob('*') if path.is_file()}
assert paths == manifest.keys()
for path,digest in manifest.items():
    assert sha256((archive/path).read_bytes()).hexdigest()==digest, path

prior = ROOT.parent/'trade34'
hashes = {path.split('/archive/')[1]: digest for digest,path in (
    line.split('  ',1) for line in (prior/'archive.sha256').read_text().splitlines())}
old = json.loads((prior/'results.json').read_text())
reruns = {(r['case'],r['seed']) for r in old['replayed']}
for seed in PLAN['seeds']:
    for case in prev['CASES']:
        source = 'correction' if (case,seed) in reruns else 'raw'
        suffix = f'{seed}/24/{case}.json.gz'
        assert hashes[source+'/budget/'+suffix] == manifest['raw/base/'+suffix]
size = PLAN['cases']*len(PLAN['seeds'])
assert all(len(list((archive/'raw'/a).rglob('*.json.gz')))==size for a in ('base','budget'))
controls.compare(archive)
paired.compare(archive)
results = {}
for name in VARIANTS:
    calc = results[name] = variant(archive, name)
    assert calc['pairs']==size and not calc['stops'] and not calc['unpaired']
    assert calc == json.loads((ROOT/(name+'.json')).read_text())
    if name in ('island','islandcash'):
        folder = 'rear' if name=='island' else 'rear-cash'
        assert len(list((archive/folder).rglob('*.json.gz')))==len(calc['rear'])
    if name != 'initial':
        assert len(list((archive/'settled').rglob('*.json.gz')))==len(calc['replayed'])
    for k,v in old['metrics']['budget'].items():
        assert calc['metrics']['base'][k]==v
    print(name,calc['pairs'],calc['failedGates'],calc['unmet'],calc['admissible'])

for folder,case,steps,source,seed in [
        ('trace','207-09',66,'correction',18402), ('probes','209-06',48,'settled',18402),
        *(('shortfalls','212-06',87,'settled',s) for s in PLAN['seeds'])]:
    def rows(path,n):
        doc,stop=ref['read'](archive/path/'budget'/str(seed)/'24'/(case+'.json.gz'),case,seed,24,n)
        assert not stop,stop
        for r in doc['rows']:
            r.pop('cpu')
        return doc['rows'][:steps+1]
    assert rows(folder,steps)==rows(source,PLAN['turns']), folder
experiments = pilots.results(archive)
assert experiments == json.loads((ROOT/'pilots.json').read_text())
print('Pilots',[(k,v['pairs'],len(v['unpaired'])) for k,v in experiments.items()])
speed = runpy.run_path('tools/trade34/speed.py')['compare']
for filename in ('speed-first.json','speed-final.json','speed-late.json'):
    print(filename,speed(json.loads((archive/filename).read_text())))

decision = selection(results, experiments)
assert decision == json.loads((ROOT/'decision.json').read_text())
choice = decision['choice']
assert diagnostics.trace(archive, results[choice]) == json.loads((ROOT/'deficits.json').read_text())
assert (ROOT/'results.json').read_bytes() == (ROOT/(choice+'.json')).read_bytes()
print('Verified', choice)

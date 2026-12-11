"""Bind two actual exports and check fresh correctness evidence before timing."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import zipfile
from generate import ARCHIVE, generate

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
ACCEPTED_SOURCE='826005ac29bd8c4a15cfb49075fb1fda8cff6ad6'
def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT).decode().strip()
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def read(path):
    return json.loads(path.read_bytes())

def check(data):
    a,c=[read(data/f'short-{k}.json') for k in ('control','candidate')]
    for key in ('views','replay','calls'):
        assert a[key]==c[key],key
    pages=c['replay']['pages']
    assert len(pages)==70 and sum(p['offers'] for p in pages)==1910
    assert c['replay']['receipts']['rows'][0]['order_entries']==107
    reference=read(HERE.parent/'observer-connected-trip/short-candidate.json')
    assert c['views']==reference['views'] and c['replay']==reference['replay']
    for k in ('edges','fixtures'):
        assert read(data/f'{k}-control.json')[k]==read(data/f'{k}-candidate.json')[k],k
    cold=read(data/'coverage-candidate.json')
    for idx,row in enumerate(cold['coverage']):
        counts=row['counts']
        assert counts['hit']==763 and counts['miss']==counts['layout_trips']==679
        assert counts.get('layout_projection',0)==(0 if idx else 980)
        assert counts.get('shared_projection_hit',0)==(980 if idx else 0)
        assert row['dated_created']==1 and row['dated_live']==0 and not row['override_active']
        assert row['layouts']==678
    assert cold['save']==a['views'][0]['save']
    assert read(data/'lifetimes.json')['lifetimes']['new_catalog_entries']==1

def freeze(data):
    check(data)
    module,generation=generate()
    assert generation==read(HERE/'generation.json')
    result=dict(accepted_source=ACCEPTED_SOURCE,archive=ARCHIVE,
                july_sha256=sha((ROOT/'build/bench/base/prior/prior/old/735.json').read_bytes()),
                browser=read(data/'short-control.json')['browser'],
                protocol_sha256=sha((HERE.parent/'observer-incremental-faction-planning/protocol.txt').read_bytes()),
                build={},module=generation['module_sha256'])
    members=[]
    for b in ('control','candidate'):
        row=read(data/f'{b}-build.json')
        row.pop('output')
        build=data/b
        row['source_tree']=git('rev-parse',row['commit']+':source')
        row['game_tree']=git('rev-parse',row['commit']+':game')
        row['assets']={p:dict(sha256=sha((build/p).read_bytes()),bytes=(build/p).stat().st_size)
                       for p in ('runtime/python.zip','runtime/engine-manifest.json','wasm/march_core.wasm',
                                 'vendor/pyodide/pyodide.asm.wasm','vendor/pyodide/pyodide.mjs','vendor/pyodide/python_stdlib.zip',
                                 'browser-engine-worker.js','browser-engine.js','app.js','view-cache.js')}
        with zipfile.ZipFile(build/'runtime/python.zip') as z:
            assert not any(name.endswith(('.so','.whl','.pyx')) for name in z.namelist())
            members.append({n:sha(z.read(n)) for n in z.namelist()})
            if b=='candidate':
                assert z.read('source/remake/trip_layout.py')==module
        result['build'][b]=row
    x,y=members
    result['bundle_difference']=sorted(k for k in x.keys()|y.keys() if x.get(k)!=y.get(k))
    assert result['bundle_difference']==['source/remake/transport_candidates.py','source/remake/trip_layout.py','source/remake/winter_forecast.py']
    a,c=result['build'].values()
    assert a['game_tree']==c['game_tree']==git('rev-parse',ACCEPTED_SOURCE+':game')
    assert a['source_tree']==git('rev-parse',ACCEPTED_SOURCE+':source')
    assert all(a['assets'][k]==c['assets'][k] for k in a['assets'] if not k.startswith('runtime/'))
    assert read(data/'short-candidate.json')['layout']['sha256']==result['module']
    return result

if __name__=='__main__':
    print(json.dumps(freeze(Path(sys.argv[1])),indent=2))

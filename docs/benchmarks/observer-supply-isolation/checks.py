"""Offline evidence checks. Use a full checkout with Git history, without private saves."""
from collections import Counter
from hashlib import sha256
import gzip
import json
from pathlib import Path
import subprocess

from analysis import analyze
from describe import describe
from builds import BASE, REVISIONS
from parity import ARMS, HERE, PRIOR, RAW, parity, read
from retained import selected


def git(*args):
    return subprocess.check_output(['git',*args], text=True).strip()


def verify_campaigns():
    reference = read('campaigns',PRIOR)
    assert read('campaigns',HERE)=={a:reference for a in ARMS}
    for label,turns in (('long',720),('cold',180)):
        data = gzip.decompress((HERE.parent/'observer-physical'/f'{label}-control.jsonl.gz').read_bytes())
        start,*rows,end = map(json.loads,data.splitlines())
        info = reference[label]
        assert sha256(data).hexdigest()==info['sha256']
        assert len(rows)==turns==end['completed']==start['turns']
        assert all(info[k]==v for k,v in (start|end).items())
        assert sum('state_checksum' in r for r in rows)==info['reloads']
        assert rows[-1]['state_checksum']==info['final_checksum']
        assert info['also_matches_archived_rows']
    assert reference['long']['input']==read('1-A')['input']
    assert sum(c['reloads'] for c in reference.values())==27


def verify_probes():
    assert json.loads(json.dumps(parity()))==read('parity',HERE)
    direct = [read('differential-'+k,HERE) for k in 'RFB']
    assert direct[-1]==read('differential',PRIOR)
    reference = [row for t in (1,181,721,736) for row in read(f'{t}-A')['views']]
    for r,f,b,v in zip(*direct,reference,strict=True):
        for calc in (r,f,b):
            assert all(calc[k]==v[k] for k in ('turn','rng','save'))
        assert not set(r['counts']) & set(f['counts'])
        assert r['counts']|f['counts']==b['counts']
    totals = sum((Counter(row['counts']) for row in direct[-1]), Counter())
    for key in ('batches','physical','shipment','trip','strict_trip','regional_meal','certified','calendar_fallback'):
        assert totals[key]>0
    print('Matched all four worker streams and scalar comparisons.',dict(totals))


def verify_inputs():
    protocol = read('revisions',HERE)['protocol']
    assert git('rev-parse',protocol+'^')==REVISIONS['A']
    path = HERE.relative_to(Path(git('rev-parse','--show-toplevel')))/'protocol.md'
    assert git('show',protocol+':'+str(path))==(HERE/'protocol.md').read_text().strip()
    supplement = (HERE/'diagnostic-revision.txt').read_text().strip()
    git('merge-base','--is-ancestor',supplement,'HEAD')
    assert git('show',supplement+':'+str(path.parent/'diagnostic.md'))==(HERE/'diagnostic.md').read_text().strip()
    for arm in 'RF':
        git('merge-base','--is-ancestor',protocol,REVISIONS[arm])
    assert git('diff','--name-only',BASE,REVISIONS['A'],'--',':!docs')==''
    meta = read('builds',HERE)
    for arm,rev in REVISIONS.items():
        spec = meta['builds'][arm]
        assert spec['commit']==rev and spec['count']==5137
        for key in ('wasm/march_core.wasm','browser-engine-worker.js','vendor/pyodide/pyodide.asm.wasm'):
            assert spec['sha256'][key]==meta['builds']['A']['sha256'][key]
        assert git('diff','--name-only',REVISIONS['A'],rev,'--','source/remake').splitlines()==meta['changed_modules'].get(arm,[])
    src = Path('tools/browser-tests/compare-supply-windows.mjs').read_text()
    original = src[src.index('async function windowFor'):src.index('for(let i=0;i<files.length')]
    assert original in (HERE/'window.mjs').read_text()


def verify_timing():
    result = analyze()
    assert json.loads(json.dumps(result))==read('results',HERE)
    assert json.loads(json.dumps(describe()))==read('diagnostic',HERE)
    if result['latency_passed']:
        import memory
        assert memory.results()==read('memory',HERE)
    else:
        assert not (HERE/'memory.json').exists() and not list(RAW.glob('memory-*.json'))
    retained = read('retained',HERE)
    arm = selected()
    assert retained['arm']==arm
    spec = read('builds',HERE)['builds'][arm]
    assert retained['python']==spec['sha256']['runtime/python.zip']
    assert retained['wasm']==spec['sha256']['wasm/march_core.wasm']
    assert retained['identity_only']==['runtime/build.json','runtime/engine-manifest.json']
    assert retained['files']==spec['count']
    assert not git('diff','--name-only',REVISIONS[arm],retained['commit'],'--',':!docs')
    print('Selected runtime',arm,'after checking all timing sessions.')


def verify_ci():
    for arm in ('R','F','final'):
        info = read('ci-'+arm,HERE)
        rev = REVISIONS[arm] if arm!='final' else read('retained',HERE)['commit']
        assert info['technical_commit']==rev
        git('merge-base','--is-ancestor',rev,'HEAD')
        assert info['force_full'] and info['event']=='workflow_dispatch'
        jobs = info['jobs']
        assert info['conclusion']=='success'
        assert len({j['id'] for j in jobs})==len(jobs)==info['passed']+info['skipped']
        assert sum(j['conclusion']=='success' for j in jobs)==info['passed']>0
        assert sum(j['conclusion']=='skipped' for j in jobs)==info['skipped']
    print('Verified CI identities for both isolated builds and retained revision.')


if __name__=='__main__':
    verify_inputs()
    verify_campaigns()
    verify_probes()
    verify_timing()
    verify_ci()

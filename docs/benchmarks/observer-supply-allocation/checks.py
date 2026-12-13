"""Public offline verification from a full Git clone. No checkpoint saves required."""
from hashlib import sha256
import gzip
import json
from pathlib import Path
import sys

from study import ARMS, REVS, HERE, RAW, PRIOR, check, git, read, verify_workers
from schedule import analyze
from chosen import selected


def inputs():
    revs = read('revisions')
    protocol = revs['protocol']
    assert git('rev-parse',protocol+'^')==REVS['A']
    path = HERE.relative_to(Path(git('rev-parse','--show-toplevel')))/'protocol.md'
    assert git('show',protocol+':'+str(path))==(HERE/'protocol.md').read_text().strip()
    git('merge-base','--is-ancestor',protocol,REVS['C'])
    assert not git('diff','--name-only',revs['main'],REVS['A'],'--',':!docs')
    builds = read('exports')
    for arm in ARMS:
        spec = builds[arm]
        assert spec['commit']==REVS[arm] and spec['files']==5137
        assert spec['modules_changed']==git('diff','--name-only',REVS['A'],REVS[arm],'--','source/remake').splitlines()
        for k,v in spec['sha256'].items():
            if k not in ('runtime/build.json','runtime/engine-manifest.json','runtime/python.zip'):
                assert v==builds['A']['sha256'][k]
        if arm in 'AR':
            assert spec['sha256']['runtime/python.zip']==read('builds',PRIOR)['builds'][arm]['sha256']['runtime/python.zip']
    src = Path('tools/browser-tests/compare-supply-windows.mjs').read_text()
    window = src[src.index('async function windowFor'):src.index('for(let i=0;i<files.length')]
    assert window in (PRIOR/'window.mjs').read_text()
    check(verify_workers(),'parity')
    print('All builds agree on the worker receipts, ordered fresh offers and independent scalar checks.')


def campaigns():
    reference = read('campaigns',PRIOR)['A']
    assert read('campaigns')=={a:reference for a in ARMS}
    for label,turns in (('long',720),('cold',180)):
        data = gzip.decompress((HERE.parent/'observer-physical'/f'{label}-control.jsonl.gz').read_bytes())
        start,*rows,end = map(json.loads,data.splitlines())
        info = reference[label]
        assert sha256(data).hexdigest()==info['sha256']
        assert len(rows)==turns==end['completed']==start['turns']
        assert all(info[k]==v for k,v in (start|end).items())
        assert sum('state_checksum' in r for r in rows)==info['reloads']
        assert rows[-1]['state_checksum']==end['final_checksum']
        assert info['also_matches_archived_rows']
    assert reference['long']['input']==read('1-A',RAW)['input']
    assert sum(c['reloads'] for c in reference.values())==27
    print('Campaign digests match both archived streams and all 27 reloads.')


def timing():
    from matched import describe
    check(describe(),'matched')
    stop = (HERE/'stop.txt').read_text().strip()
    assert git('rev-parse',stop+'^')==REVS['C']
    git('merge-base','--is-ancestor',stop,'HEAD')
    for path in ('matched-protocol.md','raw/sessions.jsonl','results.json'):
        name = (HERE/path).relative_to(Path(git('rev-parse','--show-toplevel')))
        assert git('show',stop+':'+str(name))==(HERE/path).read_text().strip()
    result = analyze()
    check(result,'results')
    if result['latency_passed']:
        import memcheck
        check(memcheck.results(),'memory')
    else:
        assert not (HERE/'memory.json').exists() and not list(RAW.glob('memory-*.json'))
    retained = read('retained')
    arm = selected()
    assert retained['arm']==arm
    spec = read('exports')[arm]
    assert retained['python']==spec['sha256']['runtime/python.zip']
    assert retained['wasm']==spec['sha256']['wasm/march_core.wasm']
    assert retained['identity_only']==['runtime/build.json','runtime/engine-manifest.json']
    assert retained['files']==spec['files']
    assert not git('diff','--name-only',REVS[arm],retained['commit'],'--',':!docs')
    print('Verified primary stop and',read('matched')['matched_blocks'],'matched blocks. Retained',arm)


def ci():
    for arm,rev in [('C',REVS['C']),('final',read('retained')['commit'])]:
        info = read('ci-'+arm)
        assert info['technical_commit']==rev
        git('merge-base','--is-ancestor',rev,'HEAD')
        assert info['force_full'] and info['event']=='workflow_dispatch'
        jobs = info['jobs']
        assert info['conclusion']=='success'
        assert len({j['id'] for j in jobs})==len(jobs)==info['passed']+info['skipped']
        assert sum(j['conclusion']=='success' for j in jobs)==info['passed']>0
        assert sum(j['conclusion']=='skipped' for j in jobs)==info['skipped']
        assert all(j['html_url'].startswith(info['url']+'/job/') for j in jobs)
    print('CI job lists match the experiment and retained technical commits.')


if __name__=='__main__':
    inputs()
    campaigns()
    timing()
    ci()

"""Public offline verification from a full Git clone. No checkpoint saves required."""
from hashlib import sha256
import gzip
import json
from pathlib import Path
import sys

from experiment import ARMS, REVS, HERE, RAW, PRIOR, check, git, read, workers, memory
from blocks import analyze
from retained57 import selected
import attribution


def inputs():
    check(workers(),'parity')
    check(attribution.verify(),'attribution')
    check(memory(),'memory')
    print('Four exports, exact observer receipts, diagnostic runs and 100-turn memory checks matched.')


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
    result = analyze()
    check(result,'results')
    from coverage57 import audit
    check(audit(),'coverage')
    stamp=read('coverage-revision')['commit']
    assert git('rev-parse',stamp+'^')==REVS['D']
    for suffix in ('diagnostic-coverage.md','coverage57.py'):
        path=(HERE/suffix).relative_to(Path(git('rev-parse','--show-toplevel')))
        assert git('show',stamp+':'+str(path))==(HERE/suffix).read_text().strip()
    retained = read('retained')
    arm = selected()
    assert retained['arm']==arm
    spec = read('exports')[arm]
    assert retained['python']==spec['sha256']['runtime/python.zip']
    assert retained['wasm']==spec['sha256']['wasm/march_core.wasm']
    assert retained['identity_only']==['runtime/build.json','runtime/engine-manifest.json']
    assert retained['files']==spec['files']
    assert not git('diff','--name-only',REVS[arm],retained['commit'],'--',':!docs')
    print('Verified',result['commands'],'timed commands. Retained',arm)


def ci():
    for arm,rev in [('D',REVS['D']),('final',read('retained')['commit'])]:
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

"""Public offline verification from a full Git clone. No checkpoint saves required."""
from hashlib import sha256
import gzip
import json
from pathlib import Path
import sys

from study66 import ARMS, REVS, HERE, RAW, PRIOR, check, git, read, workers, memory, profiles
from timing import analyze
from traces import summarize
from retained66 import selected


def inputs():
    check(workers(),'parity')
    check(summarize(),'diagnostics')
    check(profiles(),'profiles')
    check(memory(),'memory')
    print('Two exports, exact observer receipts, diagnostic runs and 100-turn memory checks matched.')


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
    assert reference['long']['input']==read('1-K',RAW)['input']
    assert sum(c['reloads'] for c in reference.values())==27
    print('Campaign digests match both archived streams and all 27 reloads.')


def timing():
    result = analyze()
    check(result,'results')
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
    first=read('ci-N-attempt-1')
    retry=read('ci-N')
    assert first['technical_commit']==retry['technical_commit']==REVS['N']
    assert first['url']==retry['url'] and first['attempt']==1 and retry['attempt']==2
    assert first['conclusion']=='failure'
    failed={j['name'] for j in first['jobs'] if j['conclusion']=='failure'}
    assert failed=={'verify / browser-ui (touch-chromium, 2)','verify / gate'}
    assert failed<={j['name'] for j in retry['jobs'] if j['conclusion']=='success'}
    assert 'TimeoutError: locator.click' in (HERE/'ci-N-attempt-1-failure.txt').read_text()
    for arm,rev in [('N',REVS['N']),('final',read('retained')['commit'])]:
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

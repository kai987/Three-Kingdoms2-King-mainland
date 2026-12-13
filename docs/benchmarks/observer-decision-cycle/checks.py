"""Check measured configurations, archived campaigns, and the three independent comparisons."""
from hashlib import sha256
import gzip
import json
import subprocess

import builds
import verify

HERE = builds.HERE


def load(name):
    return json.loads((HERE/name).read_bytes())


def check_measurements():
    measured = dict(**verify.parity(), **verify.timings(), recovery=verify.recoveries())
    assert json.loads(json.dumps(measured)) == load('results.json')
    if measured['latency_passed']:
        import memory
        assert memory.results()==load('memory.json')
    else:
        assert not (HERE/'memory.json').exists()
    archive = HERE.parent/'observer-physical'
    campaigns = load('campaigns.json')
    for key, size in [('long',720), ('cold',180)]:
        data = gzip.decompress((archive/(key+'-control.jsonl.gz')).read_bytes())
        assert sha256(data).hexdigest() == campaigns[key]['sha256']
        start,*rows,end = map(json.loads,data.splitlines())
        assert len(rows)==size==end['completed'] and start['turns']==size
        assert all(campaigns[key][k]==v for k,v in (start | end).items())
        assert sum('state_checksum' in r for r in rows)==campaigns[key]['reloads']
        assert rows[-1]['state_checksum']==end['final_checksum']
        assert campaigns[key]['also_matches_archived_rows']
    assert campaigns['long']['input'] == verify.read('1-A')['input']
    assert sum(c['reloads'] for c in campaigns.values()) == 27
    print('Verified browser pair, work counts, recovery, timing, and native reference hashes.')


def check_ci():
    keep = load('results.json')['latency_passed'] and load('memory.json')['passed']
    runs = [('candidate-ci.json', builds.EXPERIMENT)]
    if not keep:
        runs.append(('ci.json', None))
    for name, expected in runs:
        info = load(name)
        revision = info['technical_commit']
        if expected:
            assert revision == expected
        else:
            assert load('retained.json')['commit']==revision
            subprocess.run(['git','diff','--exit-code',builds.BASE,revision,'--',':!docs'],check=True)
        subprocess.run(['git','merge-base','--is-ancestor',revision,'HEAD'], check=True)
        assert info['force_full'] and info['event']=='workflow_dispatch'
        jobs = info['jobs']
        assert info['conclusion'] == 'success'
        assert len({j['id'] for j in jobs}) == len(jobs) == info['passed']+info['skipped']
        assert sum(j['conclusion']=='success' for j in jobs)==info['passed']>0
        assert sum(j['conclusion']=='skipped' for j in jobs)==info['skipped']
    if keep:
        assert not (HERE/'retained.json').exists()
        assert not subprocess.check_output(['git','diff','--name-only',builds.EXPERIMENT,'HEAD','--',':!docs'])
    print('Verified development branch CI records and retained runtime identity.')


if __name__ == '__main__':
    check_measurements()
    check_ci()

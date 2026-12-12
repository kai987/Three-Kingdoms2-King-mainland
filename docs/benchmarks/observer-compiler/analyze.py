"""Reconcile all browser receipts, qualification checks and memory comparisons."""
import gzip
import json
from hashlib import sha256
from statistics import median

from bench import gate, remaining, windows
from verify import HERE, TURNS, RAW, read, compare


def latency():
    parity=compare()
    groups=windows()
    screen=gate('screen','ABLP')
    arms=remaining(screen)
    confirm=gate('confirm',arms) if arms!='AB' else None
    timing={}
    for arm in 'LP':
        passed=arm in arms and confirm['decisions'][arm]['passed']
        timing[arm]=passed and all(row['passed'][arm] for row in groups.values())
    assert len(list(RAW.glob('confirm-*.json')))==(8*len(arms) if confirm else 0)
    return dict(parity=parity,windows=groups,screen=screen,confirm=confirm,timing=timing)


def memory(arm,count):
    for device in ('desktop','touch'):
        probes=read(f'recovery-{device}-{arm}')
        assert probes==read(f'recovery-{device}-A')
        assert probes['restart_checksum']==read('736-A')['views'][1]['save']
        assert len(probes['results'])==4
        for row in probes['results']:
            assert row['checksum']==read('736-A')['views'][0]['save']
            assert row['commands']==1 and row['fullReads']==int(row['failure']!='control')
    trace=read(f'memory-{count}-{arm}')
    assert trace['checksum']==read(f'memory-{count}-A')['checksum']
    snaps=trace['snapshots']
    assert all(r['buffers'][2]==0 for r in snaps)
    assert snaps[-1]['label']=='restored-original' and len(trace['peaks'])==count
    return dict(turns=count,peak_rss=max(trace['peaks']),max_capacity=max(r['heap'] for r in snaps),
                start_capacity=snaps[0]['heap'],checksum=trace['checksum'],buffers=snaps[-1]['buffers'],
                readiness_ms=median(read(f'{t}-{arm}')['ready_ms'] for t in TURNS))


def summarize():
    result=latency()
    builds=json.loads((HERE/'builds.json').read_text())
    assert builds['profile']['sha256']==sha256(gzip.decompress((HERE/'train.profdata.gz').read_bytes())).hexdigest()
    results={}
    for arm in 'LP':
        count=100 if result['timing'][arm] else 20
        trial=results.setdefault(count,{})
        for name in 'AB'+arm:
            if name not in trial:
                trial[name]=memory(name,count)
        stock,candidate=trial['A'],trial[arm]
        candidate['memory_passed']=(candidate['peak_rss']<=stock['peak_rss']*1.10 and
                                    candidate['max_capacity']<=stock['max_capacity']*1.20)
        candidate['eligible']=result['timing'][arm] and count==100 and candidate['memory_passed']
    result['memory']=results
    return result


if __name__=='__main__':
    print(json.dumps(summarize(),indent=2))

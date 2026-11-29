"""Verify frozen production command samples and equality with recorded arms."""
import argparse
import json
from pathlib import Path
from statistics import median


def summarize(root, case, mode, plan):
    with (root/'timing'/f'timing-{case}-{mode}'/'timing.json').open() as stream:
        report=json.load(stream)
    with (root/f'{case}-{mode}'/'execution.json').open() as stream:
        formal=json.load(stream)
    assert report['enabled']==(mode=='on') and report['protocol']==formal['protocol']
    assert all(report['runtime'][k]==formal['runtime'][k] for k in ('source','game','backend','machine','native_sha256'))
    observed=formal['commands'][formal['case']['start']]
    rows=report['rows']
    assert len(rows)==plan['samples']+plan['warmup']
    assert [r['warmup'] for r in rows]==[True]*plan['warmup']+[False]*plan['samples']
    for r in rows:
        assert all(r['receipt'][k]==observed[k] for k in ('state','rng','turn','action'))
        assert r['cpu']>0 and r['wall']>0 and r['rss_mib']>0
        misses=r['counts'].get('forecast_miss',0)
        requests=r['counts'].get('forecast_request',0)
        assert 0<=misses<=requests<=r['counts'].get('segment',0)
        if mode=='off':
            assert not requests
    samples=[r for r in rows if not r['warmup']]
    return dict(checkpoint=report['same_checkpoint'], commands=len(samples),
        cpu_median=median(r['cpu'] for r in samples), wall_median=median(r['wall'] for r in samples),
        cpu_max=max(r['cpu'] for r in samples), peak_rss=max(r['rss_mib'] for r in rows),
        cache_cold=rows[0]['counts'], cache_warm=[r['counts'] for r in samples],
        save_sizes=sorted({r['save_bytes'] for r in rows}))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw',type=Path)
    p.add_argument('protocol',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    frozen=json.loads(a.protocol.read_bytes())
    proof={'per_checkpoint':{},'timed_unit':'complete observe_turn plus compact serialization',
        'capture':'only native Python symbol counts, without legacy Recorder or raw evidence sink',
        'note':'Six measured commands and one warm-up per arm. The CPU statistic is a median.'}
    for ident in ('190','219'):
        old,new=(summarize(a.raw,ident,mode,frozen['timings']) for mode in ('off','on'))
        assert old['checkpoint']==new['checkpoint']
        factor=new['cpu_median']/old['cpu_median']
        rss_delta=new['peak_rss']-old['peak_rss']
        proof['per_checkpoint'][ident]=dict(boundary=frozen['cases'][ident]['start'],off=old,on=new,
             cpu_factor=factor,rss_delta_mib=rss_delta,passed=factor<=1.30 and rss_delta<=128)
    proof['passed']=all(r['passed'] for r in proof['per_checkpoint'].values())
    a.out.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n')
    print({k:round((r['cpu_factor']-1)*100,2) for k,r in proof['per_checkpoint'].items()})
    assert proof['passed']


if __name__=='__main__':
    main()

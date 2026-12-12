"""Recompute the end-to-end gates separately from instrumented diagnostics."""
import json
from statistics import median

from bench import gate,windows
from verify import RAW,TURNS,read,compare


def diagnostics():
    reference=read('721-A')['views']
    table={}
    for arm in 'ABCM':
        counts, phases=[read(f'{key}-{arm}')['samples'] for key in ('counts','phases')]
        rows=[]
        for view,alloc,profile in zip(reference,counts,phases,strict=True):
            for record in (alloc,profile):
                assert all(view[k]==record[k] for k in ('turn','save','rng'))
            info=profile['detail']
            times=info['exclusive_ms']
            obj=alloc['detail']['obj']
            mem=alloc['detail']['mem']
            assert obj[0]>0 and mem[0]>0
            rows.append(dict(turn=view['turn'], object_alloc_calls=obj[0]+obj[1],
                             object_free_calls=obj[3], memory_alloc_calls=mem[0]+mem[1],
                             object_reallocations=obj[2], object_requested_bytes=obj[4],
                             gc_cycles=len(info['gc']), gc_ms=sum(r[2] for r in info['gc']),
                             collected=sum(r[1] for r in info['gc']),
                             before=profile['before'], after=profile['after'],
                             **{k:times.get(k,0) for k in ('economy','transport','validation','encode','pack','view','strategic_other')}))
        table[arm]=dict(rows=rows, totals={k:sum(row[k] for row in rows) for k in rows[0] if k not in ('turn','before','after')})
    return table


def latency():
    parity=compare()
    groups=windows()
    stages={'screen':gate('screen')}
    if stages['screen']['passed']:
        stages['confirm']=gate('confirm')
    last=next(reversed(stages.values()))
    timing=all(w['passed'] for w in groups.values()) and last['passed'] and last['percent_saved']['B']>0
    return dict(parity=parity,windows=groups,stages=stages,diagnostics=diagnostics(),timing_passed=timing)


def memory():
    stats={}
    for arm in 'ABC':
        for device in ('desktop','touch'):
            probes=read(f'recovery-{device}-{arm}')
            assert probes==read(f'recovery-{device}-A')
            assert probes['restart_checksum']==read('736-A')['views'][1]['save']
            assert len(probes['results'])==4
            for row in probes['results']:
                assert row['checksum']==read('736-A')['views'][0]['save']
                assert row['commands']==1 and row['fullReads']==int(row['failure']!='control')
        trace=read('memory-'+arm)
        assert trace['checksum']==read('memory-A')['checksum']
        snaps=trace['snapshots']
        assert all(r['buffers'][2]==0 for r in snaps)
        assert snaps[-1]['label']=='restored-original'
        assert len(trace['peaks'])==len(read('memory-A')['peaks'])
        stats[arm]=dict(turns=len(trace['peaks']),peak_rss=max(trace['peaks']),
                        max_capacity=max(row['heap'] for row in snaps),
                        last_capacity=snaps[-1]['heap'],start_capacity=snaps[0]['heap'],
                        checksum=trace['checksum'],buffers=snaps[-1]['buffers'],
                        readiness_ms=median(read(f'{t}-{arm}')['ready_ms'] for t in TURNS))
    return stats


def summary():
    result=latency()
    stats=memory()
    a,c=stats['A'],stats['C']
    within=c['peak_rss']<=1.1*a['peak_rss'] and c['max_capacity']<=1.2*a['max_capacity']
    return dict(**result,memory=stats,memory_within_bounds=within,
                eligible=result['timing_passed'] and within and c['turns']==100)


if __name__=='__main__':
    print(json.dumps(summary(),indent=2))

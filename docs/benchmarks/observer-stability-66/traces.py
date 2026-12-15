"""Audit isolated July diagnostics. These data never feed timing or retention."""
import json
from statistics import median
from study66 import ARMS, RAW, REVS, read


def layout():
    k,n=(read('layout-'+a,RAW) for a in ARMS)
    assert (k['revision'],n['revision'])==(REVS['K'],REVS['N'])
    assert all(k[field]==n[field] for field in ('input','scenarios','preview','state'))
    assert n['fresh_on_second']==0<k['fresh_on_second']
    assert 0<n['containers']<k['containers']
    return dict(reduction=k['containers']-n['containers'],eliminated_copies=k['fresh_on_second'],
                fraction=1-n['containers']/k['containers'])


def v8(x):
    return x['minor_ms']+x['major_ms']


def series(mode,arm,index,sizes):
    ref=read('736-K',RAW)
    data=read(f'trace-{arm}-{mode}-{index}',RAW)
    assert data['mode']==mode
    assert all(data[k]==ref[k] for k in ('input','browser'))
    load,command,save='/api/load','/api/command','/api/save'
    sequence={'restore':[load,command,save]*4,'nosave':[load,command]*4+[save],
              'continuous':[load]+[command]*5+[save]}[mode]
    calls=data['calls']
    assert [r['op'] for r in calls]==sequence
    replies=[r for r in calls if r['op']==command]
    samples=data['samples']
    for i,(sample,r) in enumerate(zip(samples,replies,strict=True)):
        receipt=ref['views'][i if mode=='continuous' else 0]
        assert sample['turn']==receipt['turn']
        if mode=='restore' or i==len(samples)-1:
            assert all(sample[k]==receipt[k] for k in ('save','rng'))
        assert r['bytes']==sizes.setdefault(sample['turn'],r['bytes'])
        assert sample['ms']>0 and r['runtime']>=r['bridge']>0
        assert r['python']['thresholds']==[2000,10,0]
    heaps=[data['heap']]+[v[k] for v in calls for k in ('before','after')]
    assert all(0<h['inUse']<=h['inUse']+h['free']<=h['heap'] for h in heaps)
    totals={}
    for op in (load,command,save):
        ops=[r for r in calls if r['op']==op]
        totals[op]=dict(count=len(ops),worker_ms=sum(r['runtime'] for r in ops),
                        python_gc_ms=sum(r['python']['python_gc_ms'] for r in ops),
                        js_gc_ms=sum(v8(r['js']) for r in ops))
    return dict(operations=totals,ready_ms=data.get('ready_ms'),start_capacity=heaps[0]['heap'],
                heap_growth=max(x['heap'] for x in heaps)-heaps[0]['heap'],
                in_use_start=heaps[0]['inUse'],in_use_end=heaps[-1]['inUse'],
                in_use_high_sample=max(x['inUse'] for x in heaps),
                python_gc_ms=[r['python']['python_gc_ms'] for r in replies],
                full_ms=[s['ms'] for s in samples],worker_ms=[r['runtime'] for r in replies],
                js_gc_ms=[v8(s['main']) for s in samples],
                convert_ms=[r['convert'] for r in replies],
                encode_ms=[r['python']['phases']['_encode'] for r in replies],
                decorate_ms=[r['python']['phases']['_decorate_view'] for r in replies],
                outside_ms=[s['ms']-r['runtime'] for s,r in zip(samples,replies,strict=True)])


def summarize(history_only=False):
    sizes={}
    rows={}
    for arm in ('K','M','L') if history_only else ('K','M','L','K_paired','N'):
        modes=rows[arm]={}
        for mode in ('restore','nosave','continuous'):
            paired=arm in ('K_paired','N')
            obs=[series(mode,arm[0],i,sizes) for i in ((3,4) if arm=='K_paired' else (1,2))]
            assert all((o['ready_ms'] is not None)==paired for o in obs)
            medians={k:median(v for row in obs for v in row[k])
                     for k in ('full_ms','worker_ms','js_gc_ms','convert_ms','encode_ms','decorate_ms','outside_ms')}
            total_gc=lambda r:sum(op['python_gc_ms'] for op in r['operations'].values())
            modes[mode]=dict(medians=medians,replicates=obs,
                             mean_total_gc_ms=sum(map(total_gc,obs))/len(obs),
                             mean_command_gc_ms=sum(sum(r['python_gc_ms']) for r in obs)/sum(len(r['full_ms']) for r in obs),
                             by_position_gc_ms=[median(v) for v in zip(*(r['python_gc_ms'] for r in obs),strict=True)])
    return dict(layout=layout(),bytes=sizes,arms=rows)


if __name__=='__main__':
    print(json.dumps(summarize(),indent=2))

"""Verify exact game and browser receipts and recompute the frozen Stage 4.0 gates."""
import json
from statistics import median
from run import RAW, IDENTITIES, check_orders, check_rows, evaluate, read, window_summary


def metrics(rows, keys):
    return {k:median(r[k] for r in rows) for k in keys}


def verify():
    orders=check_orders()
    windows={}
    for t in (1,181,721,736):
        receipt=orders[str(t)]
        assert receipt['receipts']['checkpoint']==IDENTITIES[str(t)]
        for block in (1,2):
            for arm in 'AB':
                result=read(f'window-{t}-{block}-{arm}')
                assert result['input']==IDENTITIES[str(t)] and len(result['samples'])==5
            check_rows(read(f'window-{t}-1-A'),read(f'window-{t}-{block}-B'))
        windows[t]=dict(**window_summary(t),pages=len(receipt['pages']),
                        actions=sum(r['order_entries'] for r in receipt['receipts']['rows']))
    july=orders['736']['receipts']['rows']
    for mode in ('touch','desktop'):
        probes=read(mode)
        assert probes['continued']==july[1]['save']
        assert [r['fault'] for r in probes['samples']]==['normal','stale','malformed']
        for r in probes['samples']:
            assert r['posts']==1 and r['reads']==int(r['fault']!='normal') and r['checksum']==july[0]['save']
    check_rows(read('details-A'),read('details-B'))
    diagnostics={}
    for arm in 'AB':
        rows=read('details-'+arm)['samples']
        timing=read('server-'+arm)
        assert len(timing)==len(rows)==3
        for r in timing:
            assert r['save']==july[0]['save'] and r['rng']==july[0]['rng']
        diagnostics[arm]=dict(**metrics(rows,['encoded','decoded','transfer']),
                              **metrics([r['phases'] for r in rows],['fetch','json','hydrate','render']),
                              **metrics(timing,['json_ms','gzip_ms','pack_ms']))
    gates={}
    for stage in ['screen','confirm']:
        current=evaluate(RAW,stage)
        assert current==read(stage)
        paths=sorted(RAW.glob(stage+'-*-*.json'))
        for path in paths:
            check_rows(read('details-A'),read(path.stem))
        gates[stage]=current
        if not current['passed']:
            break
    retained=all(v['passed'] for v in windows.values()) and gates.get('confirm',{}).get('passed',False)
    memory={}
    if retained:
        control,candidate=[read('memory-'+a)['samples'] for a in 'AB']
        assert len(control)==len(candidate)==100
        for a,b in zip(control,candidate,strict=True):
            assert all(a[k]==b[k] for k in ('turn','checksum','rng'))
        for arm,rows in zip('AB',[control,candidate]):
            memory[arm]={key:dict(first=rows[0][key],peak=max(r[key] for r in rows),last=rows[-1][key])
                         for key in ('server_rss_kib','js_heap')}
    return dict(retained=retained,windows=windows,diagnostics=diagnostics,memory=memory,gates=gates)


if __name__=='__main__':
    print(json.dumps(verify(),indent=2))

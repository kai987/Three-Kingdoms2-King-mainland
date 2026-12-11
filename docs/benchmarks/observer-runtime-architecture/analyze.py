"""Recompute all comparative statistics from completed public-command receipts."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from statistics import median,mean
import sys

HERE=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_bytes())
def summarize(p):
    def get(n):return read(p/n)
    def med(rows,k):return median(r[k] for r in rows)
    gates=spec_from_file_location('turn_gate',HERE.parent/'observer-prepared-cargo-evaluation/recompute.py')
    gate=module_from_spec(gates);gates.loader.exec_module(gate)
    aa=gate.evaluate(p,'screen')
    assert aa==get('aa.json')
    freeze=get('baseline.json')
    historic=[]
    for study in ['observer-strategic-ai-runtime','observer-equipment-delta','observer-cython-pilot','observer-connected-trip','observer-python-trip']:
        old=HERE.parent/study
        m=read(next(f for f in (old/'freeze.json',old/'manifest.json') if f.is_file()))
        control=(m.get('builds') or m['build'])['control']
        for asset in ['runtime/python.zip','wasm/march_core.wasm']:
            v=control.get('assets',control)[asset]
            assert (v['sha256'] if isinstance(v,dict) else v)==freeze['assets'][asset]['sha256']
        for stage in ('screen','confirm'):
            if (old/(stage+'.json')).exists():
                stats=read(old/(stage+'.json'))['control']['pooled']
                historic.append(dict(study=study,series=stage,observations=stats['n'],median=stats['median'],p95=stats['p95']))
    matrix={}
    for turn in (1,181,721,736):
        configs={}
        for cfg in 'ABCD':
            blocks=[get(f'timing-{turn}-{idx}-{cfg}.json') for idx in ((1,2) if turn==736 else (1,))]
            rows=[r for b in blocks for r in b['samples']]
            assert all(len(b['samples'])==3 and b['input']==freeze['inputs'][str(turn)] for b in blocks)
            assert all(r['turn']==turn for r in rows)
            first=blocks[0]
            if cfg in 'AB':
                assert first['identity']['web_callback']==(cfg=='A') and first['identity']['march']['engine']=='python'
            else:
                assert not first['web_callback'] and first['march']['engine']==('rust' if cfg=='D' else 'python')
                if cfg=='D':assert first['rust_sha256']==freeze['native_sha256']
            configs[cfg]=dict(engine=med(rows,'engine_utf8_ms'),full=med(rows,'full_ms') if cfg in 'AB' else None,
                ready_ms=median(b['init_ms'] for b in blocks),n=len(rows),response_bytes=med(rows,'byte_count'),
                engine_by_position=[med(rows[i::3],'engine_utf8_ms') for i in range(3)],
                full_by_position=[med(rows[i::3],'full_ms') for i in range(3)] if cfg in 'AB' else None)
        for idx in ((1,2) if turn==736 else (1,)):
            variants=[get(f'timing-{turn}-{idx}-{cfg}.json')['samples'] for cfg in 'ABCD']
            for position in zip(*variants,strict=True):
                assert all(all(x[k]==position[0][k] for x in position) for k in ('turn','save','view','rng','byte_count'))
        matrix[str(turn)]=configs
    phases={}
    phases_raw={}
    for cfg in 'ABCD':
        rows=get(f'phases-736-1-{cfg}.json')['samples']
        phases_raw[cfg]=rows
        buckets=[]
        for r in rows:
            log=r['phases'];ex=log['exclusive_ms'];inc=log['inclusive_ms']
            assert log['calls']['wire_glue']==1 and log['calls']['session']==1 and log['calls']['view']==2
            assert abs(sum(ex.values())-inc['wire_glue'])<0.01
            assert (log['abi'][0]==0)==(cfg in 'BC')
            snapshot=ex['snapshot_dump']+ex['snapshot_load']
            authoritative=inc['session']-inc['view']
            sim=authoritative-snapshot-inc['validation']
            b=dict(simulation=sim,transaction_including_validation=authoritative,snapshot=snapshot,validation=inc['validation'],
                   strategic=inc['strategic_other'],simulation_outside_ai=sim-inc['strategic_other'],
                   transport_ex=ex['transport'],economy_ex=ex['economy'],strategic_other_ex=ex['strategic_other'],
                   view=inc['view'],session=inc['session'],pack=ex['pack'],encode=ex['encode'],
                   bridge_other=inc['wire_glue']-inc['session']-ex['pack']-ex['encode'],wire=inc['wire_glue'],
                   abi=log['abi'][1],abi_calls=log['abi'][0])
            if cfg in 'AB':
                main=r['main']
                b.update(fetch=main['fetch'],transfer_and_queue=main['fetch']-r['engine_utf8_ms']-r['conversion_ms'],
                         conversion=r['conversion_ms'],json=main['json'],hydrate=main['hydrate'],render=main['render'],full=r['full_ms'])
            buckets.append(b)
        phases[cfg]={k:med(buckets,k) for k in buckets[0]}
    receipts=[get(f'receipts-736-1-{cfg}.json')['receipts'] for cfg in 'ABCD']
    assert all(r==receipts[0] for r in receipts)
    pages=receipts[0]['pages'];row=receipts[0]['receipts']['rows'][0]
    assert len(pages)==70 and sum(r['offers'] for r in pages)==1910 and row['order_entries']==107
    for cfg in 'ABCD':
        probe=get(f'integrity-{cfg}.json')['integrity']
        assert probe['rolled_back'] and probe['recovered_save']==row['save'] and probe['rng']==row['rng']
    stream=get('matched-wasm.json')
    counts=sum(x['measured'] for x in stream['stream'])
    assert counts==73 and stream['save']==row['save']
    abi={}
    for name,samples in [('wasm',stream['samples']),('native',[get(f'matched-native-{i}.json') for i in (1,2,3)])]:
        assert all(sum(v[0] for v in s.values())==counts for s in samples)
        abi[name]=dict(calls=counts,core_ms=median(sum(v[1] for v in s.values()) for s in samples),
                       crossing_ms=median(sum(v[2] for v in s.values()) for s in samples))
    local={}
    for name in ('static','local'):
        blocks=[get(f.name) for f in sorted(p.glob(f'local-?-{name}.json'))]
        assert len(blocks)==2
        rows=[r for b in blocks for r in b['samples']]
        assert len(rows)==6 and all(r['checksum']==row['save'] for r in rows)
        if name=='local':
            ref=get('timing-736-1-A.json')['samples']
            assert all(r['view']==ref[i%3]['view'] and r['rng']==row['rng'] for i,r in enumerate(rows))
        local[name]=dict(median=med(rows,'ms'),mean=mean(r['ms'] for r in rows),
                         positions=[med(rows[i::3],'ms') for i in range(3)],sessions=[med(b['samples'],'ms') for b in blocks])
    detail=get('local-details.json')
    reference=get('timing-736-1-A.json')['samples']
    assert all(r['view']==reference[i]['view'] and r['checksum']==row['save'] for i,r in enumerate(detail['samples']))
    local['details']={k:med(detail['samples'],k) for k in ('encoded_bytes','decoded_bytes')}
    local['details'].update({k:median(r['times'][k] for r in detail['samples']) for k in detail['samples'][0]['times']})
    # Matched instrumented rows. Amdahl illustrations assume unchanged work elsewhere.
    rest=[r['full_ms']-r['phases']['inclusive_ms']['strategic_other'] for r in phases_raw['A']]
    other=median(rest)
    return dict(measured=matrix,phases=phases,historical_controls=historic,
                aa=dict(left=aa['control']['pooled'],right=aa['candidate']['pooled'],pair_ms=aa['paired_savings_ms'],wins=aa['favorable_pairs'],passed=aa['passed']),
                abi=abi,local=local,validation=dict(pages=len(pages),offers=1910,entries=107,rng=row['rng'],save=row['save']),
                static_ai_illustration=dict(outside_ai_ms=other,per_goal_permitted_ai_ms={str(v):v-other for v in (1400,1200,1000,950)},
                    with_native_ai_ms=median(x+y['phases']['inclusive_ms']['strategic_other'] for x,y in zip(rest,phases_raw['C'],strict=True))))
if __name__=='__main__':print(json.dumps(summarize(Path(sys.argv[1]) if len(sys.argv)>1 else HERE),indent=2))
